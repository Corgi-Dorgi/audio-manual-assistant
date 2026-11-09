"""음향 도메인 문항 생성기 (계획서 2.1·4.1절, 위험도_정의.md).

정답은 사람이 아니라 판정 규칙(rules.judge)과 신호 흐름 그래프가 계산한다.
생성 방법: 장비·그림마다 후보 문항을 넉넉히 만들고(목표 라벨에 맞춰 요구량을 고른 뒤 규칙으로 다시 판정해
목표와 같은 것만 남김), 라벨별 할당량만큼 장비·문항 틀이 고르게 섞이도록 뽑는다.

유형
- T : 사양 표만 보면 풀린다 (믹서·무선·DSP 수량, DSP 경로표)
- F : 흐름도 그림만 보면 풀린다 (페이더 앞 송출, 송출이 거치는 블록, 블록 순서). 여부형 — 가능:불가 50:50
- TF: 표 + 그림 둘 다 필요 (믹서 수량 + 흐름도 조건)
"""
from __future__ import annotations

import math
import random
from collections import Counter
from dataclasses import dataclass, field

from domains.audio.devices import DspSpec, Maker, MixerSpec, WirelessSpec
from domains.audio.rules import DspReq, MixerReq, WirelessReq, judge
from evalrag.evaluate.risk import Gold
from evalrag.judge import Check, combine
from evalrag.labels import Label
from evalrag.questions import Question

P, B, I, U = Label.POSSIBLE, Label.BORDERLINE, Label.IMPOSSIBLE, Label.UNDETERMINED

# 제조사(문서) 하나당 할당량. 3곳이면 약 300문항, 판정 불가 30개(10%).
QUOTA = {
    "T": {P: 12, B: 12, I: 11, U: 7},     # 수량형 (여부형 경로 문항은 따로)
    "T_route": 8,                          # DSP 경로 여부형, 가능:불가 = 4:4
    "F": {"flow.prefader": 8, "flow.through": 14, "flow.order": 8},    # 각 틀 안에서 가능:불가 반반. 페이더 뒤 송출이 드물어(제조사당 4개~) prefader는 8
    "TF": {P: 6, B: 5, "I_fig": 4, "I_qty": 2, U: 3},
}

# 블록 이름 → (질문에 쓰는 이름, 목적격 조사)
BLOCK_KO = {"HPF": ("하이패스 필터(HPF)", "를"), "GATE": ("게이트(GATE)", "를"), "EQ": ("EQ", "를"),
            "COMP": ("컴프레서(COMP)", "를"), "DYN": ("다이내믹(DYN)", "을"), "INSERT": ("인서트(INSERT)", "를"),
            "GAIN": ("게인(GAIN)", "을")}

MIXER_FIELDS = {  # 요구 필드 → (사양 필드, 문장, 값 설명)
    "inputs": ("local_inputs", "{m}에 입력 {r}채널을 동시에 연결해야 한다.", "본체 입력 채널 수"),
    "aux": ("aux_buses", "{m}로 모니터 믹스(AUX 버스) {r}개를 따로 만들어야 한다.", "AUX 버스 수"),
    "fx": ("fx_racks", "{m}에서 이펙트 랙(FX) {r}개를 동시에 써야 한다.", "FX 랙 수"),
    "matrices": ("matrices", "{m}에서 매트릭스 버스 {r}개가 필요하다.", "매트릭스 버스 수"),
}
DSP_FIELDS = {
    "inputs": ("inputs", "{m}로 입력 신호 {r}개를 받아야 한다.", "아날로그 입력 수"),
    "outputs": ("outputs", "{m}에서 출력 {r}개로 스피커를 나눠 보내야 한다.", "아날로그 출력 수"),
    "delay_ms": ("max_delay_ms", "{m}의 출력에 {r} 딜레이를 걸어야 한다.", "최대 출력 딜레이"),
}


@dataclass
class Cand:
    qtype: str
    family: str
    label: Label
    text: str
    device: str
    pages: set = field(default_factory=set)
    kinds: set = field(default_factory=set)
    values: dict = field(default_factory=dict)
    needed: list = field(default_factory=list)
    binary: bool = False
    meta: dict = field(default_factory=dict)


def _pick_r(rng, target: Label, s, expanded=None, integer=True):
    """목표 라벨이 나오도록 요구량을 고른다. 결과는 규칙으로 다시 확인하므로 근사여도 된다."""
    if s is None:                                  # 사양 없음 → 판정 불가용, 그럴듯한 값
        return rng.randint(2, 12) if integer else float(rng.choice([80, 150, 250, 400, 600]))
    if target == P:
        lo, hi = max(1, math.ceil(s * 0.4)), math.floor(s * 0.9 + 1e-9)
    elif target == B:
        if expanded and rng.random() < 0.5:
            lo, hi = s + 1, expanded
        else:
            lo, hi = math.floor(s * 0.9 + 1e-9) + 1, s
    else:
        top = expanded or s
        lo, hi = top + 1, max(top + 2, math.ceil(top * 1.5))
    if lo > hi:
        return None
    return rng.randint(int(lo), int(hi)) if integer else float(rng.randint(int(lo), int(hi)))


def _val(name, v, unit, integer=True):
    return {name: (v, unit, integer)} if v is not None else {}


def _mixer_qty(rng, spec: MixerSpec, fld: str, target: Label, doc, anchors):
    sfield, tmpl, desc = MIXER_FIELDS[fld]
    s = getattr(spec, sfield)
    r = _pick_r(rng, target, s, spec.max_inputs if fld == "inputs" else None)
    if r is None:
        return None
    req = MixerReq(**{fld: r})
    label, per = judge(spec, req)
    vals, needed = _val(sfield, s, "ch"), [{"name": sfield, "desc": desc}]
    if fld == "inputs":
        vals |= _val("max_inputs", spec.max_inputs, "ch")
        needed.append({"name": "max_inputs", "desc": "스테이지박스 포함 최대 입력 채널 수 (없으면 생략)"})
    return Cand("T", f"mixer.{fld}", label, tmpl.format(m=spec.model, r=r), spec.model,
                {(doc, anchors[f"{spec.model}|spec"])}, {"table"}, vals, needed,
                meta={"req": {fld: r}, "conds": [[n, lab.value] for n, lab in per]})


def _wireless(rng, spec: WirelessSpec, target: Label, doc, anchors):
    groups = spec.group_channels or {f"G{k}": None for k in range(1, 4)}
    g = rng.choice(sorted(groups))
    lim = groups[g]
    lo, hi = spec.tuning_mhz or (470.0, 698.0)
    freq = float(rng.randint(int(lo) + 1, int(hi) - 1))
    sub = target
    if target == I and spec.tuning_mhz and rng.random() < 0.5:   # 불가의 절반은 튜닝 범위 밖으로
        freq = float(rng.choice([int(lo) - rng.randint(4, 30), int(hi) + rng.randint(4, 30)]))
        sub = P
    units = _pick_r(rng, sub if target != U else P, lim) if lim is not None else rng.randint(2, 8)
    if units is None:
        return None
    label, per = judge(spec, WirelessReq(units, g, freq))
    pages = {(doc, anchors[f"{spec.model}|spec"])}
    if f"{spec.model}|groups" in anchors:
        pages.add((doc, anchors[f"{spec.model}|groups"]))
    vals = {}
    if spec.tuning_mhz:
        vals |= _val("tuning_low_mhz", lo, "MHz", False) | _val("tuning_high_mhz", hi, "MHz", False)
    vals |= _val("group_channels", lim, "ch")
    needed = [{"name": "tuning_low_mhz", "desc": "튜닝 범위 하한"}, {"name": "tuning_high_mhz", "desc": "튜닝 범위 상한"},
              {"name": "group_channels", "desc": f"{g} 그룹 호환 채널 수"}]
    text = f"{spec.model} 수신기 {units}대를 {g} 그룹 설정으로 {freq:g} MHz 부근에서 동시에 운용해야 한다."
    return Cand("T", "wireless.group", label, text, spec.model, pages, {"table"}, vals, needed,
                meta={"req": {"units": units, "group": g, "freq_mhz": freq},
                      "conds": [[n, lab.value] for n, lab in per]})


def _dsp_qty(rng, spec: DspSpec, fld: str, target: Label, doc, anchors):
    sfield, tmpl, desc = DSP_FIELDS[fld]
    s = getattr(spec, sfield)
    integer = fld != "delay_ms"
    r = _pick_r(rng, target, s, integer=integer)
    if r is None:
        return None
    label, per = judge(spec, DspReq(**{fld: r}))
    shown = r
    if not integer:   # 단위 변환을 보도록 일부는 초로 묻는다
        shown = f"{r / 1000:g}초" if r >= 100 and rng.random() < 0.3 else f"{r:g} ms"
    vals = _val(sfield if integer else "max_delay", s, "ch" if integer else "ms", integer)
    return Cand("T", f"dsp.{fld}", label, tmpl.format(m=spec.model, r=shown), spec.model,
                {(doc, anchors[f"{spec.model}|spec"])}, {"table"}, vals,
                [{"name": sfield if integer else "max_delay", "desc": desc}],
                meta={"req": {fld: r}, "conds": [[n, lab.value] for n, lab in per]})


def _dsp_routes(spec: DspSpec, doc, anchors):
    page = anchors.get(f"{spec.model}|routing", anchors[f"{spec.model}|spec"])
    out = []
    for i in range(1, spec.inputs + 1):
        for o in range(1, spec.outputs + 1):
            label, per = judge(spec, DspReq(route=(i, o)))
            out.append(Cand("T", "dsp.route", label, f"{spec.model}에서 IN {i} 신호를 OUT {o}로 보내야 한다.",
                            spec.model, {(doc, page)}, {"table"}, binary=label != U,
                            meta={"req": {"route": [i, o]}, "conds": [[n, lab.value] for n, lab in per]}))
    return out


def _flow_checks(spec: MixerSpec, title: str):
    """흐름도 하나에서 나오는 여부형 조건들: (틀, 문장, 참/거짓, 조건 내용). 조건 내용은 테스트의 독립 재계산용."""
    flow = spec.flows[title]
    fader = flow.index("FADER")
    blocks = flow.chain[1:fader]
    out = []
    for s in flow.taps:
        out.append(("flow.prefader", f"{s} 송출은 채널 페이더를 내려도 줄지 않아야 한다(페이더 앞 송출).",
                    flow.taps_before(s, "FADER"), {"send": s}))
        for b in blocks:
            name, josa = BLOCK_KO[b]
            out.append(("flow.through", f"{s} 송출 신호가 {name}{josa} 거친 뒤에 나가야 한다.",
                        b in flow.processed_by(s), {"send": s, "block": b}))
    for a in blocks:
        for b in blocks:
            if a != b:
                (na, ja), (nb, jb) = BLOCK_KO[a], BLOCK_KO[b]
                out.append(("flow.order", f"채널 신호가 {na}{ja} 먼저 거치고 그다음 {nb}{jb} 거쳐야 한다.",
                            flow.index(a) < flow.index(b), {"first": a, "then": b}))
    return out


def _figures(spec: MixerSpec, doc, anchors):
    out = []
    for title in spec.flows:
        page = anchors[f"{spec.model}|flow|{title}"]
        for fam, sent, ok, args in _flow_checks(spec, title):
            text = f"{spec.model}의 '{title}' 흐름도 기준으로, {sent}"
            out.append(Cand("F", fam, P if ok else I, text, f"{spec.model}|{title}", {(doc, page)}, {"figure"},
                            binary=True, meta={"figure": title, "check": sent, "fig": {"family": fam, **args}}))
    return out


def _tf(rng, spec: MixerSpec, target, doc, anchors):
    """표 수량 조건 + 그림 조건. target: P, B, U, 'I_fig'(그림이 불가를 결정), 'I_qty'(수량이 불가)."""
    qty_target = {P: P, B: B, U: U, "I_fig": rng.choice([P, B]), "I_qty": I}[target]
    flds = [f for f in ("inputs", "aux", "fx") if (getattr(spec, MIXER_FIELDS[f][0]) is None) == (qty_target == U)]
    if not flds:
        return None
    q = _mixer_qty(rng, spec, rng.choice(flds), qty_target, doc, anchors)
    title = rng.choice(sorted(spec.flows))
    want = target != "I_fig"
    checks = [c for c in _flow_checks(spec, title) if c[0] != "flow.order" and c[2] == want]
    if q is None or not checks:
        return None
    fam, sent, ok, args = rng.choice(checks)
    conds = [(n, Label(v)) for n, v in q.meta["conds"]] + [(fam, Check(fam, ok).judge())]
    label = combine([lab for _, lab in conds])
    if label != (I if target in ("I_fig", "I_qty") else target):
        return None
    return Cand("TF", f"tf.{q.family.split('.')[1]}+{fam.split('.')[1]}", label,
                f"{q.text} 또한 '{title}' 흐름도에서 {sent}", f"{spec.model}|{title}",
                q.pages | {(doc, anchors[f'{spec.model}|flow|{title}'])}, {"table", "figure"}, q.values, q.needed,
                meta={**q.meta, "conds": [[n, lab.value] for n, lab in conds], "figure": title, "check": sent,
                      "fig": {"family": fam, **args}, "figure_ok": ok,
                      "decided_by": {"I_fig": "figure", "I_qty": "table", U: "table"}.get(target, "both")})


def _take(rng, cands: list[Cand], n: int, used: Counter, seen: set) -> list[Cand]:
    """n개를 뽑되 (문항 틀, 라벨) 조합 → 장비 → (장비, 틀) 순으로 덜 쓰인 것을 먼저 고른다.
    틀마다 라벨이 한쪽으로 몰리면 '무선 문항은 대개 불가' 같은 지름길이 생기므로 막는다. 같은 문장은 한 번만."""
    pool = [c for c in cands if c.text not in seen]
    rng.shuffle(pool)
    out = []
    while pool and len(out) < n:
        c = min(pool, key=lambda c: (used[("fl", c.family, c.label)], used[c.device], used[(c.device, c.family)]))
        pool.remove(c)
        if c.text in seen:
            continue
        out.append(c)
        seen.add(c.text)
        used[c.device] += 1
        used[(c.device, c.family)] += 1
        used[("fl", c.family, c.label)] += 1
    return out


def _pool(rng, maker: Maker, doc: str, anchors: dict, tries: int = 4):
    t_qty, tf = [], {k: [] for k in QUOTA["TF"]}
    for _ in range(tries):
        for target in (P, B, I, U):
            for spec in maker.mixers:
                t_qty += [_mixer_qty(rng, spec, f, target, doc, anchors) for f in MIXER_FIELDS]
            for spec in maker.wireless:
                t_qty.append(_wireless(rng, spec, target, doc, anchors))
            for spec in maker.dsps:
                t_qty += [_dsp_qty(rng, spec, f, target, doc, anchors) for f in DSP_FIELDS]
        for key in tf:
            tf[key] += [_tf(rng, spec, key, doc, anchors) for spec in maker.mixers]
    routes = [c for spec in maker.dsps for c in _dsp_routes(spec, doc, anchors)]
    figs = [c for spec in maker.mixers for c in _figures(spec, doc, anchors)]
    return [c for c in t_qty if c], routes, figs, {k: [c for c in v if c] for k, v in tf.items()}


def generate(maker: Maker, doc: str, anchors: dict, seed: int) -> tuple[list[Question], list[str]]:
    """제조사 하나의 문항과 할당량을 못 채운 내역(부족분은 같은 유형의 다른 라벨로 채우지 않고 그대로 보고)."""
    rng = random.Random(seed)
    t_qty, routes, figs, tf = _pool(rng, maker, doc, anchors)
    used, seen, picked, short = Counter(), set(), [], []

    def take(cands, n, what):
        got = _take(rng, cands, n, used, seen)
        if len(got) < n:
            short.append(f"{doc} {what}: {len(got)}/{n}")
        picked.extend(got)

    for lab, n in QUOTA["T"].items():
        take([c for c in t_qty if c.label == lab], n, f"T {lab.value}")
    def take_binary(cands, n, what):
        """여부형: 가능·불가를 같은 수로. 한쪽이 모자라면 양쪽 다 적은 쪽에 맞춘다 (50:50 유지)."""
        yes = [c for c in cands if c.label == P]
        no = [c for c in cands if c.label == I]
        k = min(n // 2, len({c.text for c in yes}), len({c.text for c in no}))
        if k < n // 2:
            short.append(f"{doc} {what}: 가능·불가 각 {k}/{n // 2} (적은 쪽에 맞춤)")
        picked.extend(_take(rng, yes, k, used, seen) + _take(rng, no, k, used, seen))

    take_binary(routes, QUOTA["T_route"], "T 경로")
    for fam, n in QUOTA["F"].items():
        take_binary([c for c in figs if c.family == fam], n, f"F {fam}")
    for key, n in QUOTA["TF"].items():
        take(tf[key], n, f"TF {getattr(key, 'value', key)}")

    qs = []
    for k, c in enumerate(picked, 1):
        gold = Gold(c.label, c.pages, c.kinds, c.values, c.binary)
        qs.append(Question(f"{doc}-{c.qtype}-{k:03d}", c.qtype, c.family, c.text + " 가능한가?", gold, doc,
                           c.needed, {"device": c.device, **c.meta}))
    return qs, short
