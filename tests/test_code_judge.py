"""5주차: 코드 판정(②c부터) — 추출 파서, 장비 이름 거르기, 판정 코드가 정답을 재현하는지. Ollama 없이 돈다."""
from pathlib import Path

from domains.audio.decide import FIG, ROUTE, asked_device, decide, read_items
from evalrag.evaluate.causes import cause
from evalrag.evaluate.risk import CONSERVATIVE, Gold
from evalrag.generate.extract import Item, filter_device, name_on_page, parse_items, same_device
from evalrag.generate.prompt import Prompt
from evalrag.labels import Label
from evalrag.questions import load

ROOT = Path(__file__).resolve().parents[1]
DEV = load(ROOT / "data" / "questions" / "dev.jsonl")


def _truth_items(q, device=None):
    """정답 값과 정답 사실로 만든 '완벽한 추출'."""
    dev = device or asked_device(q)
    its = [Item(dev, n, v, u, q.doc, 1) for n, (v, u, _) in q.gold.values.items()]
    if "route" in q.meta.get("req", {}) and q.meta["conds"][0][1] != "판정 불가":
        its.append(Item(dev, ROUTE, q.meta["conds"][0][1] == "가능"))
    if "fig" in q.meta:
        its.append(Item(dev, FIG, q.meta.get("figure_ok", q.gold.label == Label.POSSIBLE)))
    return its


def test_code_judge_reproduces_every_dev_gold():
    """완벽하게 읽으면 코드 판정은 개발 300문항의 정답을 모두 낸다 (판정 코드에 판단 실패가 없다는 근거)."""
    assert len(DEV) == 300
    bad = [q.qid for q in DEV if decide(q, _truth_items(q)).label != q.gold.label]
    assert bad == []


def test_other_device_items_are_dropped_to_undetermined():
    q = next(q for q in DEV if q.family == "mixer.aux" and q.gold.label == Label.POSSIBLE)
    wrong = _truth_items(q, device="ZZ-M99-9")
    kept, dropped = filter_device(wrong, asked_device(q))
    assert kept == [] and len(dropped) == len(wrong)
    assert decide(q, kept).label == Label.UNDETERMINED
    # 같은 장비 이름 + 제조사 이름이 붙은 것은 남긴다
    kept, _ = filter_device(_truth_items(q, device=f"Some Maker {asked_device(q)}"), asked_device(q))
    assert decide(q, kept).label == Label.POSSIBLE


def test_dropped_condition_does_not_hide_impossible():
    """결합 규칙: 다른 조건이 불가면 사양 없는 조건이 있어도 불가 (TF에서 그림 조건만 남은 경우)."""
    q = next(q for q in DEV if q.qtype == "TF" and q.meta.get("decided_by") == "figure")
    only_fig = [it for it in _truth_items(q) if it.name == FIG]
    assert decide(q, only_fig).label == Label.IMPOSSIBLE


def test_same_device_boundaries():
    assert same_device("CA-M12X-2", "CA-M12X-2")
    assert same_device("ca-m12x-2 (mono)", "CA-M12X-2")
    assert not same_device("CA-M12X-20", "CA-M12X-2")
    assert not same_device("CA-M12X-1", "CA-M12X-2")
    assert not same_device("", "CA-M12X-2")
    assert name_on_page("CA-M8-3", "CA-M8-3\nThe CA-M8-3 is a compact") is True
    assert name_on_page("CA-M8-3", "CA-M8-30 Specifications") is False
    assert name_on_page("CA-M8-3", "  ") is None


def test_parse_items_formats():
    its, err, warn = parse_items('```json\n{"items": [{"device": "A-1", "name": "aux_buses", "value": "8 ch", '
                                 '"doc": "d", "page": "4"}, {"device": "A-1", "name": "route_exists", "value": "false"},'
                                 ' {"device": "A-1", "name": "max_inputs", "value": null}, {"name": "x", "value": "많음"}]}\n```')
    assert err is None and len(its) == 2 and len(warn) == 1
    assert its[0].value == 8.0 and its[0].unit == "ch" and its[0].page == 4
    assert its[1].value is False
    assert parse_items('{"label": "가능"}')[0] is None          # items 없음 = 형식 오류
    assert parse_items("모르겠다")[0] is None
    assert parse_items('{"items": []}')[0] == []                 # 빈 목록은 형식 오류가 아니라 '아무것도 못 읽음'


def test_extract_prompt_lists_items_and_hides_answer():
    q = next(q for q in DEV if q.qtype == "TF")
    system, user = Prompt("extract_v1").build(q.text, read_items(q), [("d", 1, "x")])
    assert '"items"' in system and '"label"' not in system
    assert FIG in user and q.meta["check"] in user
    for q in DEV:   # 읽을 항목 설명에 라벨 낱말이나 생성 메타가 새지 않는다
        sec = "\n".join(f"{it['name']} {it['desc']}" for it in read_items(q))
        assert not any(lab.value in sec for lab in Label), q.qid
        assert "figure_ok" not in sec and "decided_by" not in sec


def test_code_judged_cause_has_no_judgment_failure():
    g = Gold(Label.POSSIBLE, {("d", 1)}, {"table"}, {}, True)
    assert cause(CONSERVATIVE, g, {}, [("d", 1)], False) == "판단 실패"
    assert cause(CONSERVATIVE, g, {}, [("d", 1)], False, code_judged=True) == "읽기 실패"


def test_figure_pages_from_pdf_only():
    """그림 쪽은 PDF 이미지로 찾는다. 개발 문서의 흐름도 정답 쪽이 모두 그림 쪽에 들어가는지 본다."""
    from evalrag.ingest.figures import figure_crops, figure_pages
    pdf = ROOT / "data" / "virtual" / "corvane_audio" / "manual.pdf"
    pages, crops = figure_pages(pdf, dpi=40), figure_crops(pdf, zoom=0.5)
    gold = {p for q in DEV if q.doc == "corvane_audio" and q.qtype == "F" for _, p in q.gold.pages}
    assert gold and gold <= set(pages) and set(crops) == set(pages)
    assert all(b[:4] == b"\x89PNG" for b in pages.values())
    assert all(len(v) >= 1 for v in crops.values())
