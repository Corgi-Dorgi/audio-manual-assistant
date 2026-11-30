"""화면 1. 질문 고르기: 개발 300문항 필터, 대표 시연 문항 6개, (실시간 모드) 새 질문 만들기."""
from __future__ import annotations

import streamlit as st

from app import compose, data

TYPE_NAMES = {"T": "T 표", "F": "F 그림(흐름도)", "TF": "TF 표+그림"}


def _pick(qid: str):
    st.session_state["qid"] = qid
    st.session_state.pop("live_q", None)


def recommended():
    st.markdown("**대표 시연 문항** — 좋은 예만 고르지 않았다 (⑤의 치명, 둘 다 틀린 문항 포함)")
    cols = st.columns(3)
    for i, (qid, title, why) in enumerate(data.RECOMMENDED):
        with cols[i % 3]:
            st.button(f"{i + 1}. {title}", key=f"rec_{i}", on_click=_pick, args=(qid,), help=why,
                      width="stretch")
            st.caption(f"`{qid}` · {why}")


def browse():
    qs = data.questions()
    c1, c2, c3 = st.columns(3)
    devs = sorted({q.meta["device"].split("|")[0] for q in qs})
    dev = c1.selectbox("장비", ["(전체)"] + devs, key="f_dev")
    typ = c2.selectbox("종류", ["(전체)", "T", "F", "TF"], key="f_type",
                       format_func=lambda t: TYPE_NAMES.get(t, t))
    lab = c3.selectbox("정답 라벨", ["(전체)", "가능", "경계", "불가", "판정 불가"], key="f_label")
    pool = [q for q in qs if (dev == "(전체)" or q.meta["device"].split("|")[0] == dev)
            and (typ == "(전체)" or q.qtype == typ) and (lab == "(전체)" or q.gold.label.value == lab)]
    st.caption(f"{len(pool)}문항")
    if not pool:
        return
    ids = [q.qid for q in pool]
    cur = st.session_state.get("qid")
    idx = ids.index(cur) if cur in ids else 0
    text = {q.qid: q.text for q in pool}
    qid = st.selectbox("문항", ids, index=idx, key="f_qid", format_func=lambda k: f"{k} — {text[k][:70]}")
    if qid != cur and st.session_state.get("f_last") != qid:
        _pick(qid)
    st.session_state["f_last"] = qid


def composer():
    """실시간 모드 전용. 새 문항은 캐시에 없어 Ollama를 부른다."""
    st.markdown("**새 질문 만들기** (문항 틀 재사용, 정답은 판정 규칙이 계산)")
    docs = data.dev_docs()
    c1, c2 = st.columns(2)
    doc = c1.selectbox("제조사(가상)", docs, key="c_doc")
    model = c2.selectbox("믹서", compose.mixers(doc), key="c_model")
    kind = st.radio("틀", ["그림 문항 (흐름도 조건)", "표 문항 (믹서 수량)"], horizontal=True, key="c_kind")
    if kind.startswith("그림"):
        cands = compose.figure_candidates(doc, model)
        k = st.selectbox("조건", range(len(cands)), key="c_fig", format_func=lambda i: cands[i].text)
        q = cands[k]
    else:
        c3, c4 = st.columns(2)
        names = {"inputs": "입력 채널", "aux": "AUX 버스", "fx": "FX 랙", "matrices": "매트릭스 버스"}
        fld = c3.selectbox("항목", list(names), key="c_fld", format_func=names.get)
        r = c4.number_input("요구량", min_value=1, max_value=128, value=8, step=1, key="c_r")
        q = compose.mixer_question(doc, model, fld, int(r))
    if q is not None and st.button("이 질문으로 풀기", key="c_go"):
        st.session_state["live_q"] = q


def current():
    """지금 고른 문항 (새로 만든 문항이 있으면 그것)."""
    if st.session_state.get("live_q") is not None:
        return st.session_state["live_q"]
    qid = st.session_state.get("qid") or data.RECOMMENDED[0][0]
    st.session_state["qid"] = qid
    return data.question(qid)


def show(live: bool):
    st.subheader("1. 질문")
    recommended()
    with st.expander("개발 300문항에서 고르기", expanded=False):
        browse()
    if live:
        with st.expander("새 질문 만들기 (실시간 모드)", expanded=False):
            composer()
    q = current()
    st.markdown(f"#### {q.text}")
    meta = [f"`{q.qid}`", TYPE_NAMES[q.qtype], f"문항 틀 `{q.family}`", f"정답 **{q.gold.label.value}**"]
    if q.gold.binary:
        meta.append("여부형 (우연 정답률 50%)")
    st.caption(" · ".join(meta))
    for qid, title, why in data.RECOMMENDED:
        if qid == q.qid:
            st.info(f"시연 포인트 — {title}: {why}")
    return q
