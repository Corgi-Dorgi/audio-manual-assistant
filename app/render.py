"""가상 매뉴얼 쪽 이미지·그림 확대 크롭(디스크 캐시)과 흐름도 그래프(DOT 글). 개발 세트 문서만.

- 쪽 이미지: evalrag.ingest.pages.page_image, 크롭: evalrag.ingest.figures.figure_crops (⑤가 본 것과 같은 크롭, zoom 3).
- 렌더링 결과는 cache/demo/ 아래에 둔다 (cache/는 gitignore). 실제 제조사 매뉴얼은 렌더링하지 않는다.
- 그래프 그림은 DOT 글만 만들고 그리기는 st.graphviz_chart(브라우저의 graphviz)가 한다 → 시스템 graphviz 설치 불필요.
"""
from __future__ import annotations

from pathlib import Path

from app import data
from evalrag.ingest.figures import figure_crops
from evalrag.ingest.pages import page_image

OUT = data.ROOT / "cache" / "demo"


def page_png(doc: str, page: int, dpi: int = 90) -> Path:
    f = OUT / f"{doc}_p{page}.png"
    if not f.exists():
        OUT.mkdir(parents=True, exist_ok=True)
        f.write_bytes(page_image(data.doc_pdf(doc), page, dpi))
    return f


def crop_pngs(doc: str, page: int) -> list[Path]:
    """그 쪽의 그림 확대 크롭들 (그림이 없는 쪽이면 빈 목록). 문서 단위로 한 번 만들어 둔다."""
    mark = OUT / f"{doc}_crops.done"
    if not mark.exists():
        OUT.mkdir(parents=True, exist_ok=True)
        for p, ims in figure_crops(data.doc_pdf(doc)).items():
            for j, b in enumerate(ims):
                (OUT / f"{doc}_p{p}_crop{j}.png").write_bytes(b)
        mark.write_text("ok", encoding="utf-8")
    return sorted(OUT.glob(f"{doc}_p{page}_crop*.png"))


def _q(s: str) -> str:
    return '"' + str(s).replace('"', "'") + '"'


def graph_dot(chain: list[str], after: dict[str, str], focus: dict | None = None) -> str:
    """본선(가로 한 줄) + 송출마다 '갈라지는 지점 바로 앞 블록'에서 나가는 화살표.
    focus = 문항의 meta['fig'] (묻는 송출·블록을 진하게)."""
    focus = focus or {}
    up = [b.strip().upper() for b in chain]
    hot = {str(focus.get(k, "")).upper() for k in ("block", "first", "then")} | ({"FADER"} if focus.get("family") == "flow.prefader" else set())
    send = str(focus.get("send", "")).upper()
    lines = ["digraph G {", "rankdir=LR; nodesep=0.25; ranksep=0.35;",
             'node [shape=box, style="rounded,filled", fillcolor="#eef3fb", color="#7a8aa0", fontname="Helvetica", fontsize=11];',
             'edge [color="#7a8aa0"];']
    for b in up:
        fill = "#ffd9a8" if b in hot else "#eef3fb"
        lines.append(f'{_q("m_" + b)} [label={_q(b)}, fillcolor="{fill}"];')
    for a, b in zip(up, up[1:]):
        lines.append(f'{_q("m_" + a)} -> {_q("m_" + b)} [penwidth=2];')
    for s, a in after.items():
        su, au = s.strip().upper(), (a or "").strip().upper()
        style = 'fillcolor="#ffe08a", penwidth=2' if su == send else 'fillcolor="#ffffff"'
        lines.append(f'{_q("s_" + su)} [label={_q(s)}, shape=ellipse, {style}];')
        src = _q("m_" + au) if au in up else _q("x_" + su)
        if au not in up:   # 본선에 없는 블록 이름을 적은 경우
            lines.append(f'{src} [label={_q(a or "?")}, shape=box, style=dashed];')
        lines.append(f'{src} -> {_q("s_" + su)} [style=dashed{", color=black, penwidth=2" if su == send else ""}];')
    lines.append("}")
    return "\n".join(lines)
