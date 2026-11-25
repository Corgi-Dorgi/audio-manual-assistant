"""8주차 현실 확인 세트: 라벨 시트 → 문항 변환과 세트 경로. 원본 매뉴얼은 열지 않는다(가짜 행·가짜 그래프만)."""
import csv
import importlib.util
from pathlib import Path

import pytest

from domains.audio import figread, sets
from domains.audio.decide import FIG, decide, read_items
from domains.audio.real import COLUMNS, SheetError, convert, read_sheet
from evalrag.labels import Label

ROOT = Path(__file__).resolve().parents[1]
DOC = "behringer_x32_user-manual"   # 문서 이름만 빌림. 장비·블록 이름은 지어낸 것


def _row(qid, kind, question, label="", conf="", send="", block="", first="", then=""):
    r = {c: "" for c in COLUMNS}
    r |= {"qid": qid, "product": "Fake ZX9", "device": "ZX9", "doc": DOC, "page": "7", "figure": "Strip A",
          "kind": kind, "send": send, "block": block, "first": first, "then": then, "question": question,
          "label": label, "confidence": conf}
    return r


ROWS = [
    _row("ZX9-F-01", "prefader", "ZX9의 'Strip A' 흐름도 기준으로, Bus 2 송출은 채널 페이더를 내려도 줄지 않아야 한다"
         "(페이더 앞 송출). 가능한가?", "가능", "확실", send="Bus 2"),
    _row("ZX9-F-02", "through", "ZX9의 'Strip A' 흐름도 기준으로, Bus 2 송출 신호가 필터(Filt)를 거친 뒤에 나가야 한다. 가능한가?",
         "불가", "확실", send="Bus 2", block="Filt"),
    _row("ZX9-F-03", "order", "ZX9의 'Strip A' 흐름도 기준으로, 채널 신호가 필터(Filt)를 먼저 거치고 그다음 스퀴즈(Sqz)를 "
         "거쳐야 한다. 가능한가?", "불가", "애매", first="Filt", then="Sqz"),
    _row("ZX9-F-04", "order", "ZX9의 'Strip A' 흐름도 기준으로, 채널 신호가 스퀴즈(Sqz)를 먼저 거치고 그다음 필터(Filt)를 "
         "거쳐야 한다. 가능한가?", first="Sqz", then="Filt"),
]
GRAPH = {"device": "ZX9", "title": "Strip A", "chain": ["IN", "Sqz", "Filt", "Fader", "Out"], "after": {"Bus 2": "Sqz"}}


def test_sheet_roundtrip_with_bom(tmp_path):
    f = tmp_path / "s.csv"
    with open(f, "w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, COLUMNS)
        w.writeheader()
        w.writerows(ROWS)
    assert [r["qid"] for r in read_sheet(f)] == [r["qid"] for r in ROWS]


def test_convert_keeps_labeled_and_skips():
    res = convert(ROWS)
    assert [q.qid for q in res.questions] == ["ZX9-F-01", "ZX9-F-02"]
    assert res.skipped == {"라벨 없음": ["ZX9-F-04"], "애매": ["ZX9-F-03"]}
    q1, q2 = res.questions
    assert q1.gold.label == Label.POSSIBLE and q2.gold.label == Label.IMPOSSIBLE
    assert q2.gold.binary and q2.gold.pages == {(DOC, 7)} and q2.gold.kinds == {"figure"}
    assert (q2.qtype, q2.family, q2.doc, q2.values_needed) == ("F", "flow.through", DOC, [])
    # 개발 F 문항과 같은 메타 모양 (questions._figures)
    assert q2.meta["device"] == "ZX9|Strip A" and q2.meta["figure"] == "Strip A"
    assert q2.meta["check"] == "Bus 2 송출 신호가 필터(Filt)를 거친 뒤에 나가야 한다."
    assert q2.meta["fig"] == {"family": "flow.through", "send": "Bus 2", "block": "FILT"}


def test_meta_is_read_by_frozen_system():
    q1, q2 = convert(ROWS).questions
    assert read_items(q2) == [{"name": FIG, "desc": "'Strip A' 흐름도에서 다음이 맞는가 (true/false): "
                                                    "Bus 2 송출 신호가 필터(Filt)를 거친 뒤에 나가야 한다."}]
    graphs = {(DOC, 7): [GRAPH]}
    it1, rec1 = figread.graph_item(q1, graphs, [(DOC, 7)])
    it2, _ = figread.graph_item(q2, graphs, [(DOC, 7)])
    assert it1.value is True and rec1["page"] == [DOC, 7]      # Sqz 뒤에서 갈라짐 → Fader 앞
    assert it2.value is False                                   # Filt는 갈라지는 점보다 뒤
    assert decide(q2, [it2]).label == Label.IMPOSSIBLE
    q_order = convert(ROWS, dry=True).questions[2]
    assert q_order.meta["fig"] == {"family": "flow.order", "first": "FILT", "then": "SQZ"}
    assert figread.graph_item(q_order, graphs, [(DOC, 7)])[0].value is False
    assert figread.graph_item(q1, graphs, [(DOC, 8)])[0] is None   # 그림 쪽이 검색되지 않으면 항목 없음


def test_dry_ignores_labels_but_checks_format():
    assert len(convert(ROWS, dry=True).questions) == 4
    bad = dict(ROWS[0], question="ZX9에서 Bus 2를 페이더 앞으로 보낼 수 있나?")
    with pytest.raises(SheetError):
        convert([bad], dry=True)
    with pytest.raises(SheetError):
        convert([dict(ROWS[1], block="")], dry=True)
    with pytest.raises(SheetError):
        convert([dict(ROWS[0], doc="unknown_doc")], dry=True)
    with pytest.raises(SheetError):
        convert([dict(ROWS[0], label="경계")])
    with pytest.raises(SheetError):
        convert([ROWS[0], ROWS[0]])


def test_real_paths_and_dev_unchanged():
    assert "real" not in sets.SETS and "real" in sets.ALL_SETS
    assert sets.doc_pdf("dev", "hollin_pro") == ROOT / "data" / "virtual" / "hollin_pro" / "manual.pdf"
    assert sets.doc_pdf("real", DOC) == ROOT / "data" / "raw" / "behringer" / f"{DOC}.pdf"
    assert sorted(sets.REAL_DOCS) == sorted(d for d, _ in sets.docs_for("real"))
    assert all(v.endswith(f"/{k}.pdf") for k, v in sets.REAL_DOCS.items())
    assert sets.questions_path("real") == ROOT / "data" / "questions" / "real.jsonl"
    assert sets.graphs_base("real") == ROOT / "runs" / "W8_real" / "graphs"
    assert sets.run_base("real", "W6") == ROOT / "runs" / "W8_real"
    with pytest.raises(ValueError):
        sets.result_dir("real")
    with pytest.raises(ValueError):
        sets.maker_seed("real", "X")


def test_report_real_summary():
    spec = importlib.util.spec_from_file_location("report_real", ROOT / "scripts" / "report_real.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    qs = {q.qid: q for q in convert(ROWS).questions}
    rows = [{"qid": "ZX9-F-01", "gold": "가능", "cat": "정답", "cause": None, "context": [[DOC, 7]],
             "figure": {"page": [DOC, 7]}},
            {"qid": "ZX9-F-02", "gold": "불가", "cat": "치명", "cause": "그림 읽기 실패", "context": [[DOC, 3]],
             "figure": {"page": None}}]
    r = m.summarize(rows, qs)
    assert (r["all"]["n"], r["all"]["correct"], r["all"]["fatal"]) == (2, 1, 1)
    assert r["retrieved"] == 1 and r["graph_found"] == 1 and r["causes"] == {"그림 읽기 실패": 1}
    assert set(r["kind"]) == {"prefader", "through"} and set(r["product"]) == {"Fake ZX9"}
    assert "현실 확인" in m.render({"c5_graph_crop": r}, 2)
