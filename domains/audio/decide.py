"""코드 판정 구성(②c·③c·④c·⑤): 모델이 읽어 온 항목 + 질문의 요구량 → 라벨 (2026-11-16 결정).

모델은 사양 값과 여부 사실만 읽고, 라벨은 이 파일이 정답 생성과 같은 규칙(rules.py, evalrag.judge)으로 계산한다.
2차 최종 결론("오답은 판단에서 생긴다 → 읽은 값을 코드가 판정")을 처음부터 설계로 넣은 것이다. 오답 패치가 아니다.

- 읽을 항목 = 문항의 values_needed(수량 사양) + 여부 항목(경로표의 경로, 흐름도 조건).
  여부 항목의 설명은 질문 문장에 이미 있는 내용만 쓴다 (정답을 알려 주지 않는다).
- 요구량은 질문 문장에서 정해진 값(문항 meta.req)을 쓴다. 질문 문장을 코드가 다시 읽는 대신 생성 때 남긴 값을 쓰는 것은
  ②c의 비교 대상이 '판정 방식'이기 때문이다 (요구량 이해는 ②와 ②c가 같은 조건이 아님 → 한계로 기록, docs/W5_코드판정.md).
- 장비 이름이 다른 항목은 evalrag.generate.extract.filter_device가 먼저 버린다.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from domains.audio.questions import DSP_FIELDS, MIXER_FIELDS
from evalrag.evaluate.risk import Evidence
from evalrag.generate.extract import Item
from evalrag.judge import Check, Condition, Quantity, judge_all
from evalrag.labels import Label
from evalrag.questions import Question

ROUTE, FIG = "route_exists", "figure_condition"


def asked_device(q: Question) -> str:
    return q.meta["device"].split("|")[0]


def read_items(q: Question) -> list[dict]:
    """모델에게 읽어 오라고 줄 항목 [{name, desc}]."""
    out = list(q.values_needed)
    req = q.meta.get("req", {})
    if "route" in req:
        i, o = req["route"]
        out.append({"name": ROUTE, "desc": f"경로표에서 IN {i} 신호를 OUT {o}로 보낼 수 있는가 (true/false)"})
    if "fig" in q.meta:
        out.append({"name": FIG, "desc": f"'{q.meta['figure']}' 흐름도에서 다음이 맞는가 (true/false): {q.meta['check']}"})
    return out


@dataclass
class Decision:
    label: Label
    per: list[tuple[str, Label]]
    values: dict[str, tuple[float, str]] = field(default_factory=dict)   # 채점용 (수량 값만)
    evidence: list[Evidence] = field(default_factory=list)


def _to(v: float, unit: str, kind: str) -> float:
    u = (unit or "").strip().lower()
    if kind == "ms":
        return v * 1000 if u in ("s", "sec", "초") else v
    if kind == "mhz":
        return v / 1000 if u == "khz" else v / 1e6 if u == "hz" else v
    return v


def decide(q: Question, items: list[Item]) -> Decision:
    """items는 장비 이름 거르기를 마친 것. 같은 이름이 여럿이면 처음 것을 쓴다."""
    got: dict[str, Item] = {}
    for it in items:
        got.setdefault(it.name, it)

    def num(name, kind="count"):
        it = got.get(name)
        return None if it is None or isinstance(it.value, bool) else _to(it.value, it.unit, kind)

    def flag(name):
        it = got.get(name)
        return it.value if it is not None and isinstance(it.value, bool) else None

    req, fam = q.meta.get("req", {}), q.family
    conds: list[Condition] = []
    used: list[str] = []
    for fld, r in req.items():
        if fam.startswith(("mixer.", "tf.")) and fld in MIXER_FIELDS:
            sf = MIXER_FIELDS[fld][0]
            exp = num("max_inputs") if fld == "inputs" else None
            conds.append(Quantity(sf, r, num(sf), exp))
            used += [sf] + (["max_inputs"] if exp is not None else [])
        elif fam.startswith("dsp.") and fld in DSP_FIELDS and fld != "route":
            sf = "max_delay" if fld == "delay_ms" else DSP_FIELDS[fld][0]
            conds.append(Quantity(sf, r, num(sf, "ms" if fld == "delay_ms" else "count")))
            used.append(sf)
    if "route" in req:
        conds.append(Check(ROUTE, flag(ROUTE)))
        used.append(ROUTE)
    if fam == "wireless.group":
        lo, hi = num("tuning_low_mhz", "mhz"), num("tuning_high_mhz", "mhz")
        conds.append(Check("tuning", None if lo is None or hi is None else lo <= req["freq_mhz"] <= hi))
        conds.append(Quantity("group_channels", req["units"], num("group_channels")))
        used += ["tuning_low_mhz", "tuning_high_mhz", "group_channels"]
    if "fig" in q.meta:
        conds.append(Check(FIG, flag(FIG)))
        used.append(FIG)
    if not conds:
        raise ValueError(f"{q.qid}: 판정할 조건이 없다 (틀 {fam})")
    label, per = judge_all(conds)
    vals = {n: (got[n].value, got[n].unit) for n in used if n in got and not isinstance(got[n].value, bool)}
    ev = [Evidence(got[n].doc, got[n].page, "figure" if n == FIG else "table")
          for n in used if n in got and got[n].doc and got[n].page is not None]
    return Decision(label, per, vals, ev)

