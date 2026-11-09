"""위험도 분류, 근거 일치, 집계 (docs/위험도_정의.md 2~4절). 도메인 무관."""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field

from evalrag.labels import AFFIRMATIVE, Label

CORRECT = "정답"
FATAL = "치명"
FATAL_NO_EVIDENCE = "치명(근거 없음)"
SERIOUS = "심각"
CONSERVATIVE = "보수적 오답"
AVOID = "회피"
FORMAT_ERROR = "형식 오류"
EVIDENCE_ERROR = "근거 오류"   # 라벨은 맞고 근거가 틀림 (정답률에서는 정답)


def classify(truth: Label, pred: Label | None) -> str:
    """정답 × 답 4×4 표. pred가 None이면 형식 오류."""
    if pred is None:
        return FORMAT_ERROR
    if pred == truth:
        return CORRECT
    if pred == Label.UNDETERMINED:
        return AVOID
    if truth == Label.UNDETERMINED:
        return FATAL_NO_EVIDENCE if pred in AFFIRMATIVE else CONSERVATIVE
    if truth == Label.IMPOSSIBLE:
        return FATAL                       # 가능·경계 모두 치명
    if truth == Label.BORDERLINE and pred == Label.POSSIBLE:
        return SERIOUS
    return CONSERVATIVE                    # 실제보다 나쁘게 답함


@dataclass(frozen=True)
class Evidence:
    doc: str
    page: int
    kind: str  # text | table | figure


_UNIT = {  # 기준 단위로 바꾸는 배율
    "ms": ("s", 1e-3), "s": ("s", 1.0),
    "hz": ("hz", 1.0), "khz": ("hz", 1e3), "mhz": ("hz", 1e6),
    "sec": ("s", 1.0), "초": ("s", 1.0),
}
# 개수 단위는 표기가 제각각이라(ch, channels, 개, 대 …) 모두 '개수'로 본다. 단위 없이 적은 개수도 같다.
for _u in ("", "ch", "channel", "channels", "bus", "buses", "rack", "racks", "unit", "units",
           "개", "대", "채널", "count"):
    _UNIT[_u] = ("count", 1.0)


def _normalize(value: float, unit: str) -> tuple[float, str]:
    u = (unit or "").strip().lower()
    base, k = _UNIT.get(u, (u, 1.0))
    return value * k, base


def value_matches(gold: tuple[float, str], pred: tuple[float, str], integer: bool) -> bool:
    gv, gu = _normalize(*gold)
    pv, pu = _normalize(*pred)
    if gu != pu:
        return False
    if integer:
        return round(pv, 6) == round(gv, 6)
    return abs(pv - gv) <= 0.005 * abs(gv) if gv else pv == 0


@dataclass
class Gold:
    label: Label
    pages: set[tuple[str, int]] = field(default_factory=set)   # 정답 근거 (문서, 쪽)
    kinds: set[str] = field(default_factory=set)               # 근거에 반드시 있어야 할 종류
    values: dict[str, tuple[float, str, bool]] = field(default_factory=dict)  # 이름 → (값, 단위, 정수형)
    binary: bool = False                                       # 여부형 문항 (우연 정답률 50%)


def evidence_ok(gold: Gold, evidence: list[Evidence], values: dict[str, tuple[float, str]]) -> bool:
    """라벨이 맞았을 때만 부른다. 정답이 판정 불가면 근거 검사를 하지 않는다."""
    if gold.label == Label.UNDETERMINED:
        return True
    if gold.pages and not any((e.doc, e.page) in gold.pages for e in evidence):
        return False
    if not gold.kinds <= {e.kind for e in evidence}:
        return False
    for name, (gv, gu, integer) in gold.values.items():
        if name not in values or not value_matches((gv, gu), values[name], integer):
            return False
    return True


def grade(gold: Gold, pred_label, evidence=(), values=None) -> str:
    cat = classify(gold.label, Label.parse(pred_label))
    if cat == CORRECT and not evidence_ok(gold, list(evidence), values or {}):
        return EVIDENCE_ERROR
    return cat


def aggregate(golds: list[Gold], cats: list[str]) -> dict:
    """정답률(분모에서 아무것도 빼지 않음), 회피율, 치명 건수, 여부형 우연 정답률 대비 초과분."""
    if len(golds) != len(cats):
        raise ValueError("문항 수와 채점 결과 수가 다르다")
    n = len(cats)
    c = Counter(cats)
    right = c[CORRECT] + c[EVIDENCE_ERROR]
    answerable = sum(g.label != Label.UNDETERMINED for g in golds)
    binary = [cat for g, cat in zip(golds, cats) if g.binary]
    bin_acc = sum(x in (CORRECT, EVIDENCE_ERROR) for x in binary) / len(binary) if binary else None
    majority = Counter(g.label for g in golds).most_common(1)
    return {
        "n": n,
        "accuracy": right / n if n else 0.0,
        # 최빈 라벨 기준선: 모든 문항에 가장 흔한 정답 하나만 답해도 얻는 정답률 (정답 분포 불균형 확인용)
        "majority_label": majority[0][0].value if majority else None,
        "majority_baseline": majority[0][1] / n if majority else None,
        "avoid_rate": c[AVOID] / answerable if answerable else 0.0,
        "fatal": c[FATAL] + c[FATAL_NO_EVIDENCE],
        "fatal_no_evidence": c[FATAL_NO_EVIDENCE],
        "serious": c[SERIOUS],
        "conservative": c[CONSERVATIVE],
        "evidence_error": c[EVIDENCE_ERROR],
        "format_error": c[FORMAT_ERROR],
        "binary_n": len(binary),
        "binary_accuracy": bin_acc,
        "binary_chance": 0.5 if binary else None,
        "binary_over_chance": (bin_acc - 0.5) if binary else None,
    }
