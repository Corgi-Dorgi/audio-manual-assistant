"""모델 출력 JSON 파서: 형식 오류 규칙(라벨이 없으면 형식 오류 = 오답, 깨진 근거 항목만 버림)과 채점 연결."""
from evalrag.evaluate.risk import EVIDENCE_ERROR, FORMAT_ERROR, CORRECT, Evidence, Gold, grade, value_matches
from evalrag.generate.parse import parse_answer
from evalrag.labels import Label

GOOD = '{"label": "가능", "values": [{"name": "aux_buses", "value": 12, "unit": "bus"}], ' \
       '"evidence": [{"doc": "corvane_audio", "page": 2, "kind": "table"}]}'


def test_good():
    a = parse_answer(GOOD)
    assert a.label == Label.POSSIBLE and a.error is None and not a.warnings
    assert a.values == {"aux_buses": (12.0, "bus")}
    assert a.evidence == [Evidence("corvane_audio", 2, "table")]


def test_wrapped_in_code_fence_and_prose():
    a = parse_answer("답은 다음과 같습니다.\n```json\n" + GOOD + "\n```\n이상입니다 {괄호}")
    assert a.label == Label.POSSIBLE


def test_think_block_ignored():
    a = parse_answer('<think>{"label": "불가"} 고민</think>' + GOOD)
    assert a.label == Label.POSSIBLE


def test_format_errors():
    for text in (None, "", "   ", "가능합니다", '{"values": []}', '{"label": "아마 가능"}', '{"label": 1}',
                 '["가능"]', '{"label": "가능"'):
        a = parse_answer(text)
        assert a.label is None and a.error, text


def test_english_label_name():
    assert parse_answer('{"label": "UNDETERMINED"}').label == Label.UNDETERMINED


def test_lenient_values():
    a = parse_answer('{"label": "경계", "values": [{"name": "max_delay", "value": "341 ms"}, '
                     '{"name": "x", "value": "많음"}, {"value": 3}, {"name": "n", "value": "1,024"}]}')
    assert a.values == {"max_delay": (341.0, "ms"), "n": (1024.0, "")}
    assert len(a.warnings) == 2
    b = parse_answer('{"label": "가능", "values": {"aux_buses": 8}}')
    assert b.values == {"aux_buses": (8.0, "")}


def test_bad_evidence_items_dropped_label_kept():
    a = parse_answer('{"label": "불가", "evidence": [{"doc": "d", "page": "3", "kind": "Figure"}, '
                     '{"doc": "d", "page": "셋째", "kind": "table"}, {"doc": "d", "page": 4, "kind": "chart"}, 5]}')
    assert a.label == Label.IMPOSSIBLE
    assert a.evidence == [Evidence("d", 3, "figure")]
    assert len(a.warnings) == 3


def test_grade_from_parsed():
    gold = Gold(Label.POSSIBLE, {("corvane_audio", 2)}, {"table"}, {"aux_buses": (12, "ch", True)})
    a = parse_answer(GOOD)
    assert grade(gold, a.label, a.evidence, a.values) == CORRECT      # bus·ch 모두 '개수'
    wrong_page = parse_answer(GOOD.replace('"page": 2', '"page": 5'))
    assert grade(gold, wrong_page.label, wrong_page.evidence, wrong_page.values) == EVIDENCE_ERROR
    bad = parse_answer("가능")
    assert grade(gold, bad.label, bad.evidence, bad.values) == FORMAT_ERROR


def test_count_units_equivalent():
    for u in ("", "ch", "channels", "개", "대", "bus"):
        assert value_matches((16, "ch"), (16, u), integer=True), u
    assert not value_matches((16, "ch"), (16, "ms"), integer=True)
    assert value_matches((341, "ms"), (0.341, "초"), integer=False)
