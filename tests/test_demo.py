"""8주차 Streamlit 데모 (app/): 데이터 로더, 재생 모드 파이프라인 = 저장된 실행 결과, 각 화면이 예외 없이 그려지는지,
금지 경로(실제 매뉴얼·홀드아웃·라벨 키트)를 열지 않는지. 캐시·runs·가상 매뉴얼이 없는 클론에서는 건너뛴다."""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT, ROOT / "src", ROOT / "scripts"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from app import compose, data, render  # noqa: E402

pytest.importorskip("streamlit")
NEED = data.needed_files()
needs_files = pytest.mark.skipif(not all(NEED.values()),
                                 reason="재생 데이터 없음: " + ", ".join(k for k, v in NEED.items() if not v))


# ---------- 데이터 로더 (파일 없이) ----------
def test_check_path_blocks_forbidden():
    for bad in ("data/raw/behringer/x.pdf", "data/holdout/H1/a/manual.pdf", "data/real_check/label_sheet.csv"):
        with pytest.raises(PermissionError):
            data.check_path(ROOT / bad)
    assert data.check_path(ROOT / "data" / "questions" / "dev.jsonl")


def test_graph_dot_marks_send_and_branch():
    dot = render.graph_dot(["INPUT", "HPF", "EQ", "FADER", "MAIN"], {"AUX 1": "EQ", "AUX 2": "?"},
                           {"family": "flow.prefader", "send": "AUX 1"})
    assert '"m_EQ" -> "s_AUX 1"' in dot and '"x_AUX 2"' in dot and dot.startswith("digraph")


@needs_files
def test_loaders():
    qs = data.questions()
    assert len(qs) == 300 and data.dev_docs() == ["brisa_sonics", "corvane_audio", "hollin_pro"]
    for qid, _, _ in data.RECOMMENDED:
        assert data.question(qid).qid == qid
    rows = {r["구성"]: r for r in data.dev_table()}
    s = data.summary("c5_graph_crop")["by_type"]["ALL"]
    assert rows[data.CONFIG_NAMES["c5_graph_crop"]]["전체"] == pytest.approx(100 * s["accuracy"])
    assert data.truth_flow(data.question("corvane_audio-F-056"))["chain"][0] == "INPUT"
    assert data.truth_flow(data.question("corvane_audio-T-020")) is None


@needs_files
def test_compose_uses_generator_rules():
    doc = "corvane_audio"
    model = compose.mixers(doc)[0]
    figs = compose.figure_candidates(doc, model)
    assert figs and all(q.qtype == "F" and q.gold.binary for q in figs)
    # 개발 문항과 같은 문장이면 정답 라벨도 같다 (같은 틀·같은 규칙)
    dev = {q.text: q.gold.label for q in data.questions()}
    same = [q for q in figs if q.text in dev]
    assert same and all(dev[q.text] == q.gold.label for q in same)
    q = data.question("corvane_audio-T-020")   # CA-M32-1, AUX 11개 → 경계
    made = compose.mixer_question(doc, "CA-M32-1", "aux", 11)
    assert made.text == q.text and made.gold.label == q.gold.label
    assert compose.mixer_question(doc, "CA-M32-1", "aux", 13).gold.label.value == "불가"


# ---------- 재생 모드 파이프라인 ----------
@needs_files
def test_replay_recommended_matches_stored():
    from app import pipeline
    oll = pipeline.client(False)
    ix = pipeline.build_index(oll, data.config("c2c_text")["retrieval"])
    for qid, _, _ in data.RECOMMENDED:
        for name in data.CONFIGS:
            tr = pipeline.run(data.question(qid), name, ix, oll)
            assert tr.miss is None and tr.cached
            assert pipeline.matches_stored(tr) == {"pred": True, "cat": True, "context": True}, (qid, name)
            assert tr.conditions   # 판정 단계 설명용 조건 객체가 잡힘


@needs_files
def test_replay_unknown_question_is_cache_miss():
    from app import pipeline
    oll = pipeline.client(False)
    ix = pipeline.build_index(oll, data.config("c2c_text")["retrieval"])
    q = compose.mixer_question("corvane_audio", "CA-M32-1", "aux", 97)
    tr = pipeline.run(q, "c2c_text", ix, oll)
    assert tr.miss and tr.label is None


# ---------- 화면 (AppTest, 재생 모드) ----------
def _app():
    from streamlit.testing.v1 import AppTest
    return AppTest.from_file(str(ROOT / "app" / "demo.py"), default_timeout=180)


def _metrics(at):
    return [(m.label, m.value) for m in at.metric]


@needs_files
def test_app_renders_all_screens():
    at = _app().run()
    assert not at.exception
    labels = [t.label for t in at.tabs]
    for want in ("1. 질문", "2. 근거", "3. 판정", "4. 점수판", "5. 한계"):
        assert want in labels
    assert any("불합격" in e.value for e in at.error)          # H1 판정 그대로
    assert len(_metrics(at)) == 6                               # 나란히: 구성 2 × (답, 정답, 위험도)


@needs_files
@pytest.mark.parametrize("setting", ["②c 글 RAG + 코드 판정", "⑤ 구조 추출 (그림 확대)", "나란히 (②c | ⑤)"])
def test_app_recommended_buttons_match_stored(setting):
    at = _app().run()
    at.sidebar.radio(key="setting").set_value(setting).run()
    names = {"②c": ("c2c_text",), "⑤ ": ("c5_graph_crop",), "나란": ("c2c_text", "c5_graph_crop")}
    cfgs = next(v for k, v in names.items() if setting.startswith(k))
    for i, (qid, _, _) in enumerate(data.RECOMMENDED):
        at.button(key=f"rec_{i}").click().run()
        assert not at.exception, qid
        got = _metrics(at)
        want = []
        for n in cfgs:
            row = data.stored_rows(n)[qid]
            want += [("답 (코드 판정)", row["pred"] or "형식 오류"), ("정답", row["gold"]), ("위험도", row["cat"])]
        assert got == want, (qid, setting)
        assert not any("다르다" in e.value for e in at.error)


# ---------- 금지 경로 ----------
@needs_files
def test_app_never_opens_forbidden_paths(monkeypatch):
    import pymupdf
    opened: list[str] = []
    forbidden = [str((ROOT / f).resolve()).replace("\\", "/").lower() for f in data.FORBIDDEN]

    def hook(event, args):
        if event == "open" and args and isinstance(args[0], (str, Path)):
            opened.append(str(Path(args[0]).resolve()).replace("\\", "/").lower())

    sys.addaudithook(hook)   # 끝에 지울 수 없으므로 목록만 이 테스트에서 본다
    real_open = pymupdf.open

    def spy(*a, **k):
        if a and isinstance(a[0], (str, Path)):
            opened.append(str(Path(a[0]).resolve()).replace("\\", "/").lower())
        return real_open(*a, **k)

    monkeypatch.setattr(pymupdf, "open", spy)
    import streamlit as st
    st.cache_resource.clear()   # 앞 테스트가 만든 검색 색인을 지워 PDF를 다시 열게 한다
    at = _app().run()
    for i in range(len(data.RECOMMENDED)):
        at.button(key=f"rec_{i}").click().run()
    assert not at.exception
    assert any(p.endswith("manual.pdf") for p in opened)          # 가상 매뉴얼은 열었다 (감시가 동작함)
    bad = [p for p in opened if any(p.startswith(f) for f in forbidden)]
    assert not bad, bad
