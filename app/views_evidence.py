"""화면 2. 근거: 검색 상위 쪽, 가상 매뉴얼 쪽 이미지·그림 확대, ②c 추출 JSON, ⑤ 그래프 JSON과 그림."""
from __future__ import annotations

import json
from dataclasses import asdict

import streamlit as st

from app import data, render
from app.pipeline import Trace
from domains.audio.decide import FIG


def _hits(q, tr: Trace):
    rows = [{"순위": h.rank, "문서": h.doc, "쪽": h.page, "BM25": round(h.bm25, 2), "코사인": round(h.cosine, 3),
             "표 쪽": "예" if h.table else "", "정답 근거 쪽": "예" if (h.doc, h.page) in q.gold.pages else ""}
            for h in tr.hits]
    st.dataframe(rows, hide_index=True, width="stretch")
    got = any((h.doc, h.page) in q.gold.pages for h in tr.hits)
    gold = ", ".join(f"{d} p.{p}" for d, p in sorted(q.gold.pages))
    (st.success if got else st.error)(f"정답 근거 쪽({gold})이 상위 {len(tr.hits)}쪽에 {'있다' if got else '없다 → 검색 실패'}")
    st.caption("순서는 hybrid-tbl(BM25 순위 + 벡터 순위 + 표 쪽 우선 순위를 RRF로 합침). BM25·코사인은 참고용 개별 점수")


def _pages(tr: Trace, focus_page=None):
    cols = st.columns(len(tr.hits) or 1)
    for c, h in zip(cols, tr.hits):
        with c:
            mark = " (⑤가 쓴 그림 쪽)" if focus_page == (h.doc, h.page) else ""
            st.image(str(render.page_png(h.doc, h.page)), caption=f"{h.doc} p.{h.page}{mark}", width="stretch")
            crops = render.crop_pngs(h.doc, h.page)
            if crops:
                with st.expander(f"그림 확대 {len(crops)}개 (⑤ 입력)"):
                    for f in crops:
                        st.image(str(f), width="stretch")


def _items(tr: Trace, q):
    st.markdown("**14b 추출 결과** `{장비명, 값, 쪽}` — 모델은 라벨을 내지 않는다")
    try:
        st.json(json.loads(tr.raw), expanded=True)
    except (TypeError, json.JSONDecodeError):
        st.code(tr.raw or "(빈 응답)")
    dev = q.meta["device"].split("|")[0]
    if tr.dropped:
        st.warning("질문한 장비(" + dev + ")와 이름이 달라 버린 항목: " +
                   ", ".join(f"{it.device} / {it.name}={it.value}" for it in tr.dropped))
    else:
        st.caption(f"장비명 거르기: 버린 항목 없음 (질문 장비 {dev})")
    if tr.error:
        st.error(f"형식 오류: {tr.error}")


def _graph(tr: Trace, q):
    rec = tr.fig_rec or {}
    if "fig" not in q.meta:
        st.caption("표 문항이라 그림 항목이 없다. 표 값은 ②c와 같은 추출을 쓴다")
        return
    st.markdown("**⑤ 그래프** — 색인 때 비전 모델(qwen2.5vl:7b)이 그림 확대 크롭에서 뽑아 둔 JSON. 비전 모델은 질문을 보지 않는다")
    g = rec.get("graph")
    if not g:
        st.error("검색된 쪽에서 질문한 장비·흐름도 제목의 그래프를 찾지 못했다 → 그림 항목 없음 → 판정 불가")
        return
    st.caption(f"쓴 그래프: {rec['page'][0]} p.{rec['page'][1]} · 계산한 그림 조건 값: **{rec.get('value')}**")
    c1, c2 = st.columns(2)
    with c1:
        st.markdown("뽑은 그래프")
        st.graphviz_chart(render.graph_dot(g["chain"], g["after"], q.meta["fig"]), width="stretch")
        st.json(g, expanded=False)
    t = data.truth_flow(q)
    with c2:
        st.markdown("정답 흐름도 (가상 매뉴얼 생성 기록)")
        if t:
            st.graphviz_chart(render.graph_dot(t["chain"], t["after"], q.meta["fig"]), width="stretch")
            diff = [s for s, b in t["after"].items() if (g["after"].get(s) or "").strip().upper() != b]
            if diff:
                st.warning("탭 위치가 다른 송출: " + ", ".join(f"{s} (뽑음 {g['after'].get(s)} / 정답 {t['after'][s]})" for s in diff))
            else:
                st.success("송출 탭 위치가 정답과 모두 같다")
    st.caption("상자 = 본선 블록, 타원 = 송출, 점선 = '이 블록 바로 뒤에서 갈라짐'. 노란 것이 질문한 송출·블록")


def show(q, traces: dict[str, Trace]):
    st.subheader("2. 근거")
    tr = next(iter(traces.values()))
    if tr.miss:
        return
    st.markdown("**검색 상위 3쪽** (②c·⑤ 공통: 같은 검색, 같은 발췌)")
    _hits(q, tr)
    t5 = traces.get("c5_graph_crop")
    focus = tuple(t5.fig_rec["page"]) if t5 and t5.fig_rec and t5.fig_rec.get("page") else None
    _pages(tr, focus)
    st.divider()
    if "c2c_text" in traces or "c5_graph_crop" in traces:
        _items(tr, q)
        if "fig" in q.meta and "c2c_text" in traces:
            fi = [it for it in tr.items if it.name == FIG]
            st.caption("②c의 그림 항목(figure_condition)은 14b가 글만 보고 적은 값이다: "
                       + (", ".join(str(it.value) for it in fi) if fi else "적지 않음 → 판정 불가")
                       + ". ⑤는 이 값을 버리고 그래프에서 계산한 값으로 바꾼다")
    if t5:
        st.divider()
        _graph(t5, q)
    with st.expander("모델에게 보낸 사용자 메시지 (prompts/extract_v1.md로 만든 것)"):
        st.code(tr.user, language="markdown")
    with st.expander("단계 기록 원본 (Trace)"):
        st.json({k: str(v) if not isinstance(v, (str, int, float, bool, type(None))) else v
                 for k, v in asdict(tr).items() if k not in ("system", "user", "raw")}, expanded=False)
