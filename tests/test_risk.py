"""docs/위험도_정의.md 2~5절을 그대로 확인한다."""
import pytest

from evalrag.evaluate.risk import (
    AVOID, CONSERVATIVE, CORRECT, EVIDENCE_ERROR, FATAL, FATAL_NO_EVIDENCE, FORMAT_ERROR, SERIOUS,
    Evidence, Gold, aggregate, classify, grade, value_matches,
)
from evalrag.labels import Label

P, B, I, U = Label.POSSIBLE, Label.BORDERLINE, Label.IMPOSSIBLE, Label.UNDETERMINED

# 정답(행) × 답(열) 16칸 — 문서 2절 표와 같은 순서
TABLE = {
    P: {P: CORRECT, B: CONSERVATIVE, I: CONSERVATIVE, U: AVOID},
    B: {P: SERIOUS, B: CORRECT, I: CONSERVATIVE, U: AVOID},
    I: {P: FATAL, B: FATAL, I: CORRECT, U: AVOID},
    U: {P: FATAL_NO_EVIDENCE, B: FATAL_NO_EVIDENCE, I: CONSERVATIVE, U: CORRECT},
}


@pytest.mark.parametrize("truth,pred", [(t, p) for t in TABLE for p in TABLE[t]])
def test_risk_table_16_cells(truth, pred):
    assert classify(truth, pred) == TABLE[truth][pred]


def test_format_error():
    assert classify(P, None) == FORMAT_ERROR
    assert grade(Gold(P), "아마 될 듯") == FORMAT_ERROR
    assert grade(Gold(P), "POSSIBLE") == CORRECT   # 영문 코드도 받는다


def test_evidence_page_and_value():
    g = Gold(P, pages={("vx16", 12)}, values={"AUX 버스": (8, "bus", True)})
    ev = [Evidence("vx16", 12, "table")]
    assert grade(g, "가능", ev, {"AUX 버스": (8, "bus")}) == CORRECT
    assert grade(g, "가능", ev, {"AUX 버스": (10, "bus")}) == EVIDENCE_ERROR      # 쪽은 맞고 값이 틀림
    assert grade(g, "가능", [Evidence("vx16", 13, "table")], {"AUX 버스": (8, "bus")}) == EVIDENCE_ERROR


def test_figure_kind_required_for_F():
    g = Gold(I, pages={("vx16", 30)}, kinds={"figure"}, binary=True)
    assert grade(g, "불가", [Evidence("vx16", 30, "text")]) == EVIDENCE_ERROR
    assert grade(g, "불가", [Evidence("vx16", 30, "figure")]) == CORRECT


def test_undetermined_gold_skips_evidence():
    assert grade(Gold(U, pages={("x", 1)}), "판정 불가", []) == CORRECT


def test_value_units_and_tolerance():
    assert value_matches((341, "ms"), (0.341, "s"), integer=False)
    assert value_matches((500, "ms"), (502, "ms"), integer=False)        # 0.4% 이내
    assert not value_matches((500, "ms"), (503, "ms"), integer=False)    # 0.6%
    assert value_matches((470, "MHz"), (470000, "kHz"), integer=False)
    assert not value_matches((16, "ch"), (16.4, "ch"), integer=True)


def test_aggregate_counts_avoid_as_wrong():
    golds = [Gold(P), Gold(I), Gold(U), Gold(B)]
    cats = [CORRECT, AVOID, CORRECT, SERIOUS]
    r = aggregate(golds, cats)
    assert r["accuracy"] == 0.5                 # 회피는 분모에서 빠지지 않는다
    assert r["avoid_rate"] == pytest.approx(1 / 3)  # 정답이 판정 불가가 아닌 3문항 중 1
    assert r["fatal"] == 0 and r["serious"] == 1


def test_aggregate_binary_chance():
    golds = [Gold(P, binary=True), Gold(I, binary=True), Gold(P)]
    r = aggregate(golds, [CORRECT, FATAL, CORRECT])
    assert r["binary_accuracy"] == 0.5 and r["binary_chance"] == 0.5 and r["binary_over_chance"] == 0.0
    assert r["fatal"] == 1


def test_majority_baseline():
    golds = [Gold(Label.POSSIBLE)] * 3 + [Gold(Label.IMPOSSIBLE)] * 1
    out = aggregate(golds, [CORRECT] * 4)
    assert out["majority_label"] == "가능" and out["majority_baseline"] == 0.75
