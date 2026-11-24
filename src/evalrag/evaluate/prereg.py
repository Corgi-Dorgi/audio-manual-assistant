"""사전 등록 합격선 판정 (7주차). 도메인 무관 — 입력은 run_baseline.py의 answers.jsonl 행(dict).

- 정답 = 채점 '정답' + '근거 오류' (risk.aggregate와 같은 규칙, 분모에서 아무것도 빼지 않음)
- 치명 = 분류가 '치명'으로 시작하는 모든 것 ('치명', '치명(근거 없음)')
- 문항 수가 등록 때 가정(of)과 다르면 정답 기준은 비율로 환산(올림)하고 경고한다. 치명 상한은 환산하지 않는다.
"""
from __future__ import annotations

import math
from collections import Counter

from evalrag.evaluate.causes import CAUSES
from evalrag.evaluate.risk import AVOID, CORRECT, EVIDENCE_ERROR
from evalrag.labels import Label

TYPES = ["ALL", "T", "F", "TF"]


def is_correct(cat: str) -> bool:
    return cat in (CORRECT, EVIDENCE_ERROR)


def is_fatal(cat: str) -> bool:
    return (cat or "").startswith("치명")


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float] | None:
    """이항 비율의 Wilson 점수 신뢰구간 (기본 95%)."""
    if n == 0:
        return None
    p = k / n
    den = 1 + z * z / n
    mid = (p + z * z / (2 * n)) / den
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return max(0.0, mid - half), min(1.0, mid + half)


def _pick(rows: list[dict], qtypes) -> list[dict]:
    return [r for r in rows if qtypes is None or r["qtype"] in qtypes]


def judge(rows: list[dict], criteria: list[dict]) -> tuple[list[dict], list[str]]:
    """기준별 결과와 경고. 결과: {id, name, kind, n, value, need(정답 최소)/max(치명 최대), ok}."""
    res, warns = [], []
    for c in criteria:
        sub = _pick(rows, c["qtypes"])
        n = len(sub)
        r = {"id": c["id"], "name": c["name"], "kind": c["kind"], "n": n, "of": c["of"]}
        if c["kind"] == "correct":
            k = sum(is_correct(x["cat"]) for x in sub)
            need = c["min"]
            if n != c["of"]:
                need = math.ceil(c["min"] * n / c["of"] - 1e-9)
                warns.append(f"기준 {c['id']} {c['name']}: 문항 {n}개(등록 {c['of']}개) → "
                             f"합격선 {c['min']}/{c['of']}을 비율로 환산해 {need}/{n}")
            r |= {"value": k, "need": need, "ok": k >= need}
        elif c["kind"] == "fatal":
            k = sum(is_fatal(x["cat"]) for x in sub)
            if n != c["of"]:
                warns.append(f"기준 {c['id']} {c['name']}: 문항 {n}개(등록 {c['of']}개), "
                             f"치명 상한 {c['max']}건은 환산하지 않음")
            r |= {"value": k, "max": c["max"], "ok": k <= c["max"]}
        else:
            raise ValueError(f"모르는 기준 종류: {c['kind']}")
        res.append(r)
    return res, warns


def type_stats(rows: list[dict]) -> dict[str, dict]:
    """유형별 정답률·95% Wilson 구간·회피율(분모: 정답이 판정 불가가 아닌 문항)·치명·최빈 라벨 기준선.
    여부형 우연 정답률은 문항 메타가 필요하므로 부르는 쪽이 summary.json에서 붙인다."""
    out = {}
    for t in TYPES:
        sub = _pick(rows, None if t == "ALL" else [t])
        n = len(sub)
        k = sum(is_correct(r["cat"]) for r in sub)
        answerable = sum(r["gold"] != Label.UNDETERMINED.value for r in sub)
        maj = Counter(r["gold"] for r in sub).most_common(1)
        out[t] = {"n": n, "correct": k, "accuracy": k / n if n else None, "ci95": wilson(k, n),
                  "avoid": sum(r["cat"] == AVOID for r in sub),
                  "avoid_rate": sum(r["cat"] == AVOID for r in sub) / answerable if answerable else None,
                  "fatal": sum(is_fatal(r["cat"]) for r in sub),
                  "majority_label": maj[0][0] if maj else None,
                  "majority_baseline": maj[0][1] / n if maj else None}
    return out


def cause_table(rows: list[dict]) -> dict[str, dict[str, int]]:
    """원인 분류 × 유형 (오답만). 원인 순서는 causes.CAUSES."""
    out = {}
    for c in CAUSES:
        line = {t: sum(r.get("cause") == c and (t == "ALL" or r["qtype"] == t) for r in rows) for t in TYPES}
        if line["ALL"]:
            out[c] = line
    return out


def ev_device_summary(rows: list[dict]) -> dict:
    """근거 쪽 장비 이름 지표: 근거 쪽 수 [있음, 없음, 글자 없는 쪽], 이름 없는 쪽을 근거로 든 문항 수(전체·치명)."""
    tot = [0, 0, 0]
    for r in rows:
        for i, v in enumerate(r.get("ev_device") or [0, 0, 0]):
            tot[i] += v
    missing = [r for r in rows if (r.get("ev_device") or [0, 0, 0])[1] > 0]
    return {"pages": {"있음": tot[0], "없음": tot[1], "글자 없음": tot[2]},
            "rows_with_missing": len(missing),
            "fatal_rows_with_missing": sum(is_fatal(r["cat"]) for r in missing),
            "fatal_rows": sum(is_fatal(r["cat"]) for r in rows)}


def headline(set_name: str, results: list[dict], stats: dict) -> str:
    """결과 첫 줄 (prereg 4절 1, 수정 ㄴ): 합격 여부 + 전체 치명 건수."""
    ok = sum(r["ok"] for r in results)
    f = {t: stats[t]["fatal"] for t in TYPES}
    tail = f"기준 {ok}/{len(results)} 충족, 전체 치명 {f['ALL']}건 (T {f['T']} · F {f['F']} · TF {f['TF']})"
    if set_name == "H1":
        return f"{'합격' if ok == len(results) else '불합격'} — {tail}"
    if set_name == "H2":
        return f"판정 없음, 참고 — {tail}"
    return f"개발 점검(공식 판정 아님) — {tail}"
