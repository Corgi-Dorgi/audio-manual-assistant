"""신호 흐름도 그리기. 양식(Style)을 바꿔 같은 그래프를 여러 모양으로 그린다.

- 개발 세트 양식: S1 사각형+글자, S2 둥근 상자+기호(범례), S3 타원+선 종류(범례)
- H2 전용 양식: H2 세로 배치+평행사변형+약어 — 개발 세트에서는 절대 쓰지 않는다
송출선은 갈라지는 점 → 아래 차선 → 송출 상자 위쪽 가운데로 들어간다(상자 테두리와 겹치지 않게).
"""
from __future__ import annotations

from dataclasses import dataclass

from PIL import Image, ImageDraw, ImageFont

from domains.audio.flowgraph import ChannelFlow

FONT = r"C:\Windows\Fonts\malgun.ttf"


@dataclass(frozen=True)
class Style:
    name: str
    shape: str          # rect | round | ellipse | para
    font: int           # 블록 글꼴 크기(px)
    tap: str            # text | symbol | dash | abbrev
    vertical: bool = False
    fill: str = "white"


STYLES = {
    "S1": Style("S1", "rect", 26, "text"),
    "S2": Style("S2", "round", 20, "symbol"),
    "S3": Style("S3", "ellipse", 22, "dash"),
    "H2": Style("H2", "para", 18, "abbrev", vertical=True, fill="#e6e6e6"),
}
DEV_STYLES = ("S1", "S2", "S3")
HOLDOUT_STYLES = ("H2",)

LEGEND = {
    "symbol": "●  pre-fader send     ○  post-fader send",
    "dash": "- - -  pre-fader send     ───  post-fader send",
    "abbrev": "PF = pre-fader tap,  AF = after-fader tap",
}


class _Canvas:
    """주축(u: 신호 진행 방향)·교차축(v) 좌표를 실제 x·y로 바꿔 그린다. 세로 양식이면 축을 뒤집는다."""

    def __init__(self, w_u, w_v, vertical):
        self.vertical = vertical
        size = (w_v, w_u) if vertical else (w_u, w_v)
        self.img = Image.new("RGB", size, "white")
        self.d = ImageDraw.Draw(self.img)

    def xy(self, u, v):
        return (v, u) if self.vertical else (u, v)

    def box(self, u, v, wu, wv):  # 주축 시작 u, 교차축 시작 v, 크기
        (x0, y0), (x1, y1) = self.xy(u, v), self.xy(u + wu, v + wv)
        return min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1)


def _shape(d: ImageDraw.ImageDraw, b, st: Style):
    x0, y0, x1, y1 = b
    if st.shape == "rect":
        d.rectangle(b, outline="black", width=3, fill=st.fill)
    elif st.shape == "round":
        d.rounded_rectangle(b, radius=14, outline="black", width=3, fill=st.fill)
    elif st.shape == "ellipse":
        d.ellipse(b, outline="black", width=3, fill=st.fill)
    else:  # para
        k = (x1 - x0) * 0.12
        d.polygon([(x0 + k, y0), (x1, y0), (x1 - k, y1), (x0, y1)], outline="black", width=2, fill=st.fill)


def _arrow(d, p, q, vertical):
    d.line([p, q], fill="black", width=3)
    x, y = q
    a = [(x, y), (x - 8, y - 12), (x + 8, y - 12)] if vertical else [(x, y), (x - 12, y - 8), (x - 12, y + 8)]
    d.polygon(a, fill="black")


def _segments(d, pts, dashed):
    for p, q in zip(pts, pts[1:]):
        if not dashed:
            d.line([p, q], fill="black", width=2)
            continue
        (x0, y0), (x1, y1) = p, q
        n = max(1, int(((x1 - x0) ** 2 + (y1 - y0) ** 2) ** 0.5 // 12))
        for i in range(0, n, 2):
            t0, t1 = i / n, min(1, (i + 1) / n)
            d.line([(x0 + (x1 - x0) * t0, y0 + (y1 - y0) * t0), (x0 + (x1 - x0) * t1, y0 + (y1 - y0) * t1)],
                   fill="black", width=2)


def draw_flow(flow: ChannelFlow, st: Style, title: str) -> Image.Image:
    f = ImageFont.truetype(FONT, st.font)
    fs = ImageFont.truetype(FONT, max(14, st.font - 8))
    n = len(flow.chain)
    # 블록 크기 (주축, 교차축). 세로 양식은 상자를 가로로 넓게 둔다
    bu, bv = (st.font * 2.8, st.font * 6.5) if st.vertical else (st.font * 5.6, st.font * 2.8)
    gap = st.font * 3.2
    m_u, m_v = 50, 110                             # 여백, 제목 공간
    sends = sorted(flow.taps, key=lambda s: (flow.taps[s], s))
    lane0 = m_v + bv + 40
    lane_step = st.font * 1.8
    send_row = lane0 + lane_step * len(sends) + 20
    w_u = int(2 * m_u + n * bu + (n - 1) * gap)
    w_v = int(send_row + bv + 60 + (40 if st.tap in LEGEND else 0))
    c = _Canvas(w_u, w_v, st.vertical)
    d = c.d
    tx, ty = (30, 20)
    d.text((tx, ty), title, fill="black", font=ImageFont.truetype(FONT, max(18, st.font - 2)))

    starts = [m_u + i * (bu + gap) for i in range(n)]
    for u, name in zip(starts, flow.chain):
        b = c.box(u, m_v, bu, bv)
        _shape(d, b, st)
        d.text(((b[0] + b[2]) / 2, (b[1] + b[3]) / 2), name, fill="black", font=f, anchor="mm")
    mid = m_v + bv / 2
    for u0, u1 in zip(starts, starts[1:]):
        _arrow(d, c.xy(u0 + bu, mid), c.xy(u1, mid), st.vertical)

    # 송출 상자 열: 갈라지는 점 순서대로 왼쪽부터 배치
    fader = flow.index("FADER")
    col_w = max(bu * 0.9, (w_u - 2 * m_u) / max(1, len(sends)))
    count = {k: list(flow.taps.values()).count(k) for k in set(flow.taps.values())}
    used: dict[int, int] = {}
    for j, s in enumerate(sends):
        k = flow.taps[s]
        dup = used.get(k, 0)
        used[k] = dup + 1
        # 같은 위치에서 여럿 갈라지면 블록 사이 간격 안에서 고르게 벌린다
        u_tap = starts[k] + bu + gap * (0.15 + 0.6 * (dup + 0.5) / count[k])
        lane = lane0 + lane_step * j
        u_box = m_u + col_w * j + (col_w - bu * 0.9) / 2
        u_in = u_box + bu * 0.45
        if abs(u_in - u_tap) < 20:                                 # 짧은 꺾임 대신 곧게 내린다
            u_box += u_tap - u_in
            u_in = u_tap
        pts = [c.xy(u_tap, mid), c.xy(u_tap, lane), c.xy(u_in, lane), c.xy(u_in, send_row)]
        pre = k < fader
        _segments(d, pts, dashed=(st.tap == "dash" and pre))
        x, y = c.xy(u_tap, mid)
        if st.tap == "symbol":
            r = 7
            d.ellipse([x - r, y - r, x + r, y + r], fill="black" if pre else "white", outline="black", width=3)
        else:
            d.ellipse([x - 6, y - 6, x + 6, y + 6], fill="black")
        if st.tap in ("text", "abbrev"):
            label = ("PRE" if pre else "POST") if st.tap == "text" else ("PF" if pre else "AF")
            # 글자는 그 송출의 차선 바로 위, 자기 세로선 옆에 둔다 → 같은 위치 송출끼리 겹치지 않음
            lx, ly = c.xy(u_tap + 6, lane - fs.size - 4)
            d.text((lx, ly), label, fill="black", font=fs)
        b = c.box(u_box, send_row, bu * 0.9, bv)
        _shape(d, b, st)
        d.text(((b[0] + b[2]) / 2, (b[1] + b[3]) / 2), s, fill="black", font=f, anchor="mm")

    if st.tap in LEGEND:
        pos = (20, w_u - 32) if st.vertical else (m_u, w_v - 35)
        d.text(pos, LEGEND[st.tap], fill="black", font=fs)
    return c.img
