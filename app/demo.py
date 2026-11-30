"""8주차 Streamlit 데모: 질문 → 검색된 쪽 → (②c) 글에서 값 추출 / (⑤) 그림 그래프 → 코드 판정 → 위험도.

실행:  .venv/Scripts/python.exe -m streamlit run app/demo.py   (docs/데모_실행.md)
- 재생 모드(기본): cache/ollama.sqlite의 응답과 runs/의 그래프로 Ollama 없이 같은 파이프라인을 돈다.
- 실시간 모드: Ollama가 떠 있으면 같은 파이프라인이 실제로 호출한다 (프롬프트·판정·파서·검색은 동결 그대로).
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT, ROOT / "src", ROOT / "scripts"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import streamlit as st  # noqa: E402

from app import data, pipeline, views_evidence, views_judge, views_question, views_scores  # noqa: E402

SETTINGS = {"②c 글 RAG + 코드 판정": ("c2c_text",), "⑤ 구조 추출 (그림 확대)": ("c5_graph_crop",),
            "나란히 (②c | ⑤)": ("c2c_text", "c5_graph_crop")}


@st.cache_resource(show_spinner="검색 색인 준비 (가상 매뉴얼 3개)")
def index(live: bool):
    return pipeline.build_index(pipeline.client(live), data.config("c2c_text")["retrieval"])


@st.cache_resource(show_spinner=False, max_entries=256)
def trace(qid: str, name: str, live: bool):
    return pipeline.run(data.question(qid), name, index(live), pipeline.client(live))


def sidebar() -> tuple[bool, tuple[str, ...]]:
    st.sidebar.title("음향 매뉴얼 판정 데모")
    mode = st.sidebar.radio("모드", ["재생 (캐시, Ollama 없이)", "실시간 (Ollama 호출)"], key="mode")
    live = mode.startswith("실시간")
    if live and not pipeline.ollama_up():
        st.sidebar.error("Ollama가 응답하지 않는다 → 재생 모드로 돈다. scripts/start_ollama.ps1로 켠다")
        live = False
    elif live:
        st.sidebar.success("Ollama 연결됨. 캐시에 없는 요청만 새로 호출한다")
    setting = st.sidebar.radio("설정", list(SETTINGS), index=2, key="setting")
    st.sidebar.divider()
    st.sidebar.caption("문서·그림은 개발용 가상 매뉴얼(Corvane·Hollin·Brisa)만. 홀드아웃은 점수만, "
                       "실제 매뉴얼은 숫자와 문항 문장만 보여 준다.")
    missing = [k for k, ok in data.needed_files().items() if not ok]
    if missing:
        st.sidebar.warning("없는 파일: " + ", ".join(missing))
    return live, SETTINGS[setting]


def main():
    st.set_page_config(page_title="음향 매뉴얼 판정 데모", layout="wide")
    live, names = sidebar()
    tabs = st.tabs(["1. 질문", "2. 근거", "3. 판정", "4. 점수판", "5. 한계"])
    with tabs[0]:
        q = views_question.show(live)
    try:
        if st.session_state.get("live_q") is q:   # 새로 만든 문항: 캐시 키(qid)가 없으니 바로 푼다
            traces = {n: pipeline.run(q, n, index(live), pipeline.client(live)) for n in names}
        else:
            with st.spinner("푸는 중"):
                traces = {n: trace(q.qid, n, live) for n in names}
    except pipeline.CacheMiss as e:   # 색인 준비(쪽 임베딩)부터 캐시에 없음
        st.error(f"재생에 필요한 캐시가 없다: {e}")
        traces = {}
    if any((t.miss or "").startswith("Ollama") for t in traces.values()):
        trace.clear()   # 실시간 호출 실패는 기억하지 않는다 (다시 누르면 다시 호출)
    if not live and traces and all(t.miss for t in traces.values()):
        with tabs[0]:
            st.warning("재생 모드: 이 질문의 응답이 캐시에 없다. 실시간 모드(Ollama)에서 풀 수 있다.")
    with tabs[1]:
        if traces:
            views_evidence.show(q, traces)
    with tabs[2]:
        if traces:
            views_judge.show(q, traces)
    with tabs[3]:
        views_scores.scores()
    with tabs[4]:
        views_scores.limits()


main()
