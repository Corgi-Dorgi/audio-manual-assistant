"""4주차: 표 칸 표시 쪽 글자, 프롬프트 파일, 오답 원인 분류. Ollama 없이 돈다."""
from pathlib import Path

from evalrag.evaluate.causes import cause
from evalrag.evaluate.risk import CORRECT, EVIDENCE_ERROR, FATAL_NO_EVIDENCE, FORMAT_ERROR, AVOID, CONSERVATIVE, Gold
from evalrag.generate.prompt import Prompt
from evalrag.ingest.pages import pdf_pages_marked
from evalrag.labels import Label

ROOT = Path(__file__).resolve().parents[1]


def test_prompt_file_sections_and_fill():
    p = Prompt("answer_v1")
    assert "판정 불가" in p.system and "=== " not in p.system and "{question}" not in p.system
    _, user = p.build("X에서 AUX 4개. 가능한가?", [{"name": "aux_buses", "desc": "AUX 버스 수"}],
                      [("doc_a", 3, "| Aux (monitor) buses | 8 |")])
    assert "[doc=doc_a page=3]" in user and "- aux_buses: AUX 버스 수" in user and "X에서 AUX" in user
    _, empty = p.build("Q", [], [])
    assert "(발췌 없음)" in empty and "(없음" in empty


def test_marked_pages_find_tables_without_truth():
    """표 쪽은 PDF에서 찾는다. 개발 매뉴얼 하나로 표 줄이 칸 표시로 바뀌는지만 본다(정답 파일과의 대조는 문서에 기록)."""
    pages, tbl = pdf_pages_marked(ROOT / "data" / "virtual" / "corvane_audio" / "manual.pdf", "corvane_audio")
    assert len(pages) == 10 and tbl
    text = {p: t for _, p, t in pages}
    some = next(iter(sorted(tbl)))[1]
    assert "| Parameter | Value |" in text[some]
    assert text[3] == "" and ("corvane_audio", 3) not in tbl     # 그림만 있는 쪽 (3주차 발견): 글자가 없다


G = Gold(Label.POSSIBLE, {("d", 2)}, {"table"}, {"aux": (12, "ch", True)})
G_UND = Gold(Label.UNDETERMINED, {("d", 2)}, {"table"}, {})


def test_cause_order():
    assert cause(CORRECT, G, {}, [("d", 2)], False) is None
    assert cause(EVIDENCE_ERROR, G, {}, [("d", 2)], False) is None
    assert cause(FORMAT_ERROR, G, {}, None, False) == "형식"
    assert cause(AVOID, G, {}, None, False) == "발췌 없음"
    assert cause(AVOID, G, {}, [("d", 1)], True) == "검색 실패"          # 검색 실패가 그림 필요보다 먼저
    assert cause(AVOID, G, {}, [("d", 2)], True) == "그림 필요"
    assert cause(FATAL_NO_EVIDENCE, G_UND, {"aux": (6, "")}, [("d", 2)], False) == "지어냄"
    assert cause(CONSERVATIVE, G, {"aux": (10, "ch")}, [("d", 2)], False) == "읽기 실패"
    assert cause(CONSERVATIVE, G, {}, [("d", 2)], False) == "읽기 실패"         # 값을 안 적음
    assert cause(CONSERVATIVE, G, {"aux": (12, "")}, [("d", 2)], False) == "판단 실패"
