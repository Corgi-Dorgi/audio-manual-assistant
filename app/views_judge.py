"""화면 3. 판정: 코드 판정 단계별 설명, 최종 답 vs 정답, 위험도 16칸 표 (docs/위험도_정의.md 2절)."""
from __future__ import annotations

import streamlit as st

from app import data
from app.pipeline import Trace, matches_stored
from domains.audio.decide import FIG, ROUTE
from evalrag.evaluate.risk import CORRECT, EVIDENCE_ERROR, classify
from evalrag.judge import MARGIN, Check, Quantity, combine
from evalrag.labels import Label

LABELS = list(Label)
CAT_COLOR = {"정답": "#d8f0dc", "근거 오류": "#e6f0d8", "보수적 오답": "#fff3cd", "회피": "#eeeeee",
             "심각": "#ffd9a8", "치명": "#ffb3b3", "치명(근거 없음)": "#ffb3b3"}


def _names(q) -> dict[str, str]:
    out = {v["name"]: v["desc"] for v in q.values_needed}
    out |= {FIG: "흐름도 조건", ROUTE: "경로표의 경로", "tuning": "튜닝 범위 안", "group_channels": "그룹 호환 채널 수"}
    return out


def _flow_text(q, tr: Trace) -> str:
    """⑤ 그림 조건 값이 어떻게 나왔는지 (그래프 + figread.flow_check와 같은 정의를 말로)."""
    rec = tr.fig_rec or {}
    g, fig = rec.get("graph"), q.meta.get("fig", {})
    if not g:
        return "그래프 없음 → 그림 항목 없음"
    up = [b.strip().upper() for b in g["chain"]]
    after = {k.strip().upper(): (v or "").strip().upper() for k, v in g["after"].items()}
    fam = fig.get("family")
    if fam == "flow.order":
        a, b = fig["first"], fig["then"]
        if a in up and b in up:
            return f"본선 순서: {a}는 {up.index(a) + 1}번째, {b}는 {up.index(b) + 1}번째 → '{a} 먼저'는 {up.index(a) < up.index(b)}"
        return f"본선에 {a} 또는 {b}가 없음 → 계산 불가"
    s = fig["send"].upper()
    t = after.get(s)
    if t is None or t not in up:
        return f"{s}의 갈라지는 지점을 그래프에서 못 찾음 → 계산 불가"
    k = up.index(t)
    if fam == "flow.prefader":
        f = up.index("FADER") if "FADER" in up else None
        return (f"{s}는 {t}({k + 1}번째) 바로 뒤에서 갈라짐, FADER는 {f + 1}번째 → 페이더 앞인가 = {k < f}"
                if f is not None else "본선에 FADER 없음 → 계산 불가")
    passed = up[1:k + 1]
    return f"{s}가 갈라지기 전에 거친 블록: {' → '.join(passed) or '(없음)'} → {fig['block']} 포함 = {fig['block'] in passed}"


def _cond_rows(q, tr: Trace) -> list[dict]:
    names, rows = _names(q), []
    for c in tr.conditions:
        lab = c.judge().value
        if isinstance(c, Quantity):
            r, s = c.required, c.limit
            if s is None:
                how = f"필요 {r:g}, 사양을 읽지 못함(또는 매뉴얼에 없음) → 판정 불가"
            elif r <= s:
                m = (s - r) / s if s > 0 else 1.0
                how = (f"필요 {r:g} ≤ 사양 {s:g}, 여유 (s − r) / s = ({s:g} − {r:g}) / {s:g} = {100 * m:.1f}% "
                       f"{'≥' if lab == '가능' else '<'} {100 * MARGIN:.0f}% → {lab}")
            elif c.expanded_limit is not None and r <= c.expanded_limit:
                how = f"필요 {r:g} > 본체 {s:g}, 확장 장비 포함 {c.expanded_limit:g} 이내 → 경계"
            else:
                how = f"필요 {r:g} > 사양 {s:g}" + (f" (확장 포함 {c.expanded_limit:g})" if c.expanded_limit else "") + " → 불가"
            kind = "수량형"
        else:
            how = {None: "값 없음 → 판정 불가", True: "참 → 가능", False: "거짓 → 불가"}[c.ok]
            if c.name == FIG and tr.fig_rec is not None:
                how = _flow_text(q, tr) + f" · {how}"
            elif c.name == FIG:
                how = "14b가 글 발췌만 보고 적은 참·거짓 · " + how
            kind = "여부형"
        rows.append({"조건": names.get(c.name, c.name), "종류": kind, "계산": how, "조건 라벨": lab})
    return rows


def _risk_table(gold: Label, pred: Label | None) -> str:
    head = "".join(f"<th>{p.value}</th>" for p in LABELS)
    body = ""
    for t in LABELS:
        cells = ""
        for p in LABELS:
            cat = classify(t, p)
            hit = t == gold and p == pred
            bg = CAT_COLOR.get(cat, "#fff") if hit else "#fafafa"
            border = "3px solid #c00" if hit and cat.startswith("치명") else "3px solid #333" if hit else "1px solid #ddd"
            cells += (f"<td style='background:{bg};border:{border};padding:6px;text-align:center;"
                      f"font-weight:{700 if hit else 400};color:{'#000' if hit else '#888'}'>{cat}</td>")
        body += f"<tr><th style='padding:6px'>{t.value}</th>{cells}</tr>"
    return (f"<table style='border-collapse:collapse;font-size:0.9em'><tr><th>정답 ↓ / 답 →</th>{head}</tr>"
            f"{body}</table>")


def one(q, tr: Trace, title: str):
    st.markdown(f"##### {title}")
    if tr.miss:
        if isinstance(tr.miss, str) and tr.miss.startswith("Ollama"):
            st.error(tr.miss + " (모델 적재 중이면 잠시 뒤 다시 시도)")
        else:
            st.warning("재생 모드: 이 질문은 캐시에 없다. 사이드바에서 '실시간 모드'로 바꾸면 Ollama로 푼다.")
        return
    rows = _cond_rows(q, tr)
    if rows:
        st.dataframe(rows, hide_index=True, width="stretch")
        comb = combine([Label(r["조건 라벨"]) for r in rows])
        st.caption(f"결합 규칙: 불가가 하나라도 있으면 불가 > 값 없는 조건이 있으면 판정 불가 > 경계가 있으면 경계 > 가능 "
                   f"→ **{comb.value}**")
    pred = Label.parse(tr.label)
    c1, c2, c3 = st.columns(3)
    c1.metric("답 (코드 판정)", tr.label or "형식 오류")
    c2.metric("정답", q.gold.label.value)
    c3.metric("위험도", tr.cat)
    if tr.cat.startswith("치명"):
        st.error(f"치명: 정답은 '{q.gold.label.value}'인데 '{tr.label}'(된다)라고 답했다. 원인 분류: {tr.cause}")
    elif tr.cat in (CORRECT, EVIDENCE_ERROR):
        st.success("라벨 정답" + (" (근거 쪽·값이 정답 근거와 달라 '근거 오류'로 따로 셈)" if tr.cat == EVIDENCE_ERROR else ""))
    else:
        st.warning(f"{tr.cat} · 원인 분류: {tr.cause}")
    st.markdown(_risk_table(q.gold.label, pred), unsafe_allow_html=True)
    m = matches_stored(tr)
    if m is not None:
        ok = all(m.values())
        (st.caption if ok else st.error)(
            f"저장된 실행 결과(runs/…/{tr.config}/answers.jsonl)와 {'같다' if ok else '다르다: ' + str(m)}"
            + (" · 응답은 캐시에서" if tr.cached else " · 이번에 Ollama를 새로 호출"))


def show(q, traces: dict[str, Trace]):
    st.subheader("3. 판정")
    st.caption("라벨은 모델이 아니라 domains/audio/decide.py가 정답 생성과 같은 규칙(evalrag.judge, 경계 여유 10%)으로 계산한다")
    cols = st.columns(len(traces))
    for c, (name, tr) in zip(cols, traces.items()):
        with c:
            one(q, tr, data.CONFIG_NAMES[name])
