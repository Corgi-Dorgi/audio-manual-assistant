"""8주차 보충(사후 변형): 벡터 그림 어댑터. 코드로 만든 합성 PDF만 쓴다(원본 매뉴얼은 열지 않는다)."""
import importlib.util
import io
import json
import subprocess
import sys
from pathlib import Path

import pymupdf
import pytest
from PIL import Image

from domains.audio import retrieved, sets
from evalrag.ingest import figures as F

ROOT = Path(__file__).resolve().parents[1]


def _table(page, x0=60, y0=80, rows=12, cols=6, w=70, h=18):
    """표 테두리: 가로선 rows+1개, 세로선 cols+1개 (경로 ~20개)."""
    sh = page.new_shape()
    for i in range(rows + 1):
        sh.draw_line((x0, y0 + i * h), (x0 + cols * w, y0 + i * h))
        sh.finish(color=(0, 0, 0))
    for j in range(cols + 1):
        sh.draw_line((x0 + j * w, y0), (x0 + j * w, y0 + rows * h))
        sh.finish(color=(0, 0, 0))
    sh.commit()
    for i in range(rows):
        page.insert_text((x0 + 4, y0 + i * h + 13), f"row {i}", fontsize=9)


def _diagram(page, x0=60, y0=300, n=24, rotate=0):
    """블록 다이어그램 흉내: 상자 n×n/4개와 그 사이 선, 상자마다 이름표 (경로 수백 개)."""
    sh = page.new_shape()
    for i in range(n):
        for j in range(n // 4):
            x, y = x0 + j * 70, y0 + i * 18
            sh.draw_rect(pymupdf.Rect(x, y, x + 40, y + 12))
            sh.finish(color=(0, 0, 0))
            sh.draw_line((x + 40, y + 6), (x + 70, y + 6))
            sh.finish(color=(0, 0, 0))
            sh.draw_line((x + 20, y + 12), (x + 20, y + 18))
            sh.finish(color=(0, 0, 0))
    sh.commit()
    for i in range(n):
        page.insert_text((x0 + 2, y0 + i * 18 + 9), f"B{i}", fontsize=6, rotate=rotate)


@pytest.fixture
def pdf(tmp_path):
    doc = pymupdf.open()
    _table(doc.new_page())                       # 1: 표 쪽
    p2 = doc.new_page()                          # 2: 표 + 다이어그램
    _table(p2, y0=40, rows=10)
    _diagram(p2)
    doc.new_page().insert_text((72, 72), "text only page")   # 3: 글만
    p4 = doc.new_page()                          # 4: 글자를 세로로 돌린 다이어그램
    _diagram(p4, rotate=90)
    f = tmp_path / "synthetic.pdf"
    doc.save(f)
    return f


def test_regions_skip_tables_and_text(pdf):
    with pymupdf.open(pdf) as doc:
        assert F.vector_regions(doc[0]) == []
        assert F.vector_regions(doc[2]) == []
        regs = F.vector_regions(doc[1])
        assert len(regs) == 1
        box, n = regs[0]
        assert n >= F.VEC_MIN_OBJECTS
        assert box.y0 >= 290            # 표(위쪽)는 다이어그램 영역에 들어가지 않는다
        assert len(doc[0].get_drawings()) < F.VEC_MIN_OBJECTS


def test_vector_crops_pages_and_size(pdf):
    out = F.figure_vector_crops(pdf)
    assert sorted(out) == [2, 4] and len(out[2]) == 1
    assert F.figure_vector_crops(pdf, pages={4}).keys() == {4}
    assert F.figure_vector_crops(pdf, pages=set()) == {}
    for ims in out.values():
        w, h = Image.open(io.BytesIO(ims[0])).size
        assert max(w, h) <= F.VEC_MAX_SIDE + 1
    # 래스터 함수(동결)는 벡터만 있는 쪽을 그림으로 보지 않는다 — 8주차에 발견한 문제
    assert F.figure_crops(pdf) == {} and F.figure_pages(pdf) == {}


def test_zoom_rule():
    assert F.vector_zoom(pymupdf.Rect(0, 0, 300, 200)) == 3.0
    assert F.vector_zoom(pymupdf.Rect(0, 0, 1000, 500)) == pytest.approx(2.0)


def test_rotated_text_turns_crop(pdf):
    with pymupdf.open(pdf) as doc:
        box, _ = F.vector_regions(doc[3])[0]
        _, ang = F.with_text(doc[3], box)
        _, ang0 = F.with_text(doc[1], F.vector_regions(doc[1])[0][0])
    assert ang in (90, 270) and ang0 == 0
    upright = Image.open(io.BytesIO(F.figure_vector_crops(pdf, pages={2})[2][0])).size
    turned = Image.open(io.BytesIO(F.figure_vector_crops(pdf, pages={4})[4][0])).size
    assert (upright[0] > upright[1]) != (turned[0] > turned[1])   # 같은 모양의 그림이 돌아가 있다


def test_page_union_and_caption_rejected():
    assert retrieved.page_union([[("a", 1), ("b", 2)], [("a", 1), ("a", 3)]]) == {"a": {1, 3}, "b": {2}}
    with pytest.raises(ValueError):
        retrieved.retrieve({"captions": "x", "mode": "bm25", "k": 3}, [], "dev", None)


@pytest.mark.parametrize("opt", [["--vector"], ["--only-retrieved", "c5_graph_crop"]])
def test_extract_options_real_only(opt):
    r = subprocess.run([sys.executable, str(ROOT / "scripts" / "extract_graphs.py"), "--count", *opt],
                       capture_output=True, cwd=ROOT)
    assert r.returncode != 0 and "real" in r.stderr.decode("utf-8", "replace")


def test_vec_config_matches_crop_except_graphs():
    a = json.loads((ROOT / "configs" / "c5_graph_crop.json").read_text(encoding="utf-8"))
    b = json.loads((ROOT / "configs" / "c5_graph_vec.json").read_text(encoding="utf-8"))
    for k in ("model", "prompt", "judge", "retrieval"):
        assert a[k] == b[k]
    assert b["figure"] == {"mode": "graph", "graphs": "graph_v1_vec"} and b["desc"].startswith("사후 변형")


def test_report_real_post_hoc_and_retrieval_check(tmp_path, monkeypatch):
    spec = importlib.util.spec_from_file_location("report_real", ROOT / "scripts" / "report_real.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    d = tmp_path / "graph_v1_vec"
    d.mkdir()
    (d / "_retrieved.json").write_text(json.dumps(
        {"pages": {"doc": [3, 7]}, "per_q": {"Q1": [["doc", 7], ["doc", 3]], "Q2": [["doc", 7]]}}), encoding="utf-8")
    monkeypatch.setattr(sets, "graphs_base", lambda s: tmp_path)
    cfg = {"desc": "사후 변형(8주차)", "figure": {"mode": "graph", "graphs": "graph_v1_vec"}}
    rows = [{"qid": "Q1", "context": [["doc", 7], ["doc", 3]]}, {"qid": "Q2", "context": [["doc", 9]]}]
    assert m.post_hoc(cfg) and not m.post_hoc({"desc": "⑤(b)"})
    assert m.retrieval_check(rows, cfg) == {"rows": 2, "same_as_extract": 1, "outside_extracted_pages": 1}
    assert m.retrieval_check(rows, {"figure": None}) is None
