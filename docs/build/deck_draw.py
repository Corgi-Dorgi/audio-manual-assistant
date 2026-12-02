"""쉬운 설명 덱용 그림 부품 — 도형으로 직접 그리는 노선도(신호 흐름도 비유)와 가로 막대.

실제 매뉴얼 그림은 쓰지 않는다. 모든 그림은 도형으로 새로 그린다.
"""
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR

from deck_lib import C, DARK, GREY, MUTED, RED, WHITE, P, R, box, line, text

ROUTE = RED          # 본선(마이크 → 스피커)
BRANCH = '257DE0'    # 갈라지는 선(무대 모니터)


def station(slide, cx, cy, d, color, name):
    s = box(slide, cx - d / 2, cy - d / 2, d, d, WHITE, color, shape=MSO_SHAPE.OVAL, name=name, lw=2.5)
    return s


def route_map(slide, x0, y, xs, labels, branch_at, branch_label, branch_dy=1.1, size=11, d=0.3, lw=7,
              label_w=1.3, mark=None, prefix='Route', reach=0.9, label_below=False):
    """가로 본선 노선도. xs: 정류장 x 좌표(인치), branch_at: 갈라지는 x, 갈림 정류장은 그 아래 branch_dy.

    mark: (텍스트, 크기) — 갈림길 위에 붙는 작은 표시.
    """
    line(slide, xs[0], y, xs[-1], y, ROUTE, lw, name=prefix + ' main')
    by = y + branch_dy
    bx_end = branch_at + (xs[1] - xs[0]) * reach
    line(slide, branch_at, y, branch_at, by, BRANCH, lw, name=prefix + ' branch down')
    line(slide, branch_at, by, bx_end, by, BRANCH, lw, name=prefix + ' branch right')
    for i, (x, t) in enumerate(zip(xs, labels)):
        station(slide, x, y, d, ROUTE, '%s stop %d' % (prefix, i + 1))
        text(slide, x - label_w / 2, y + d / 2 + 0.06, label_w, 0.3, [P(t, size, True, DARK, align=C)],
             name='%s label %d' % (prefix, i + 1))
    station(slide, bx_end, by, d, BRANCH, prefix + ' stop branch')
    if label_below:
        text(slide, bx_end - label_w / 2, by + d / 2 + 0.06, label_w, 0.3, [P(branch_label, size, True, BRANCH, align=C)],
             name=prefix + ' label branch')
    else:
        text(slide, bx_end + d / 2 + 0.08, by - 0.16, label_w + 0.2, 0.32, [P(branch_label, size, True, BRANCH)],
             anchor=MSO_ANCHOR.MIDDLE, name=prefix + ' label branch')
    dot = box(slide, branch_at - 0.07, y - 0.07, 0.14, 0.14, DARK, None, shape=MSO_SHAPE.OVAL, name=prefix + ' fork')
    if mark:
        t, sz = mark
        text(slide, branch_at - 0.9, y - d / 2 - 0.42, 1.8, 0.3, [P(t, sz, True, RED, align=C)],
             anchor=MSO_ANCHOR.BOTTOM, name=prefix + ' fork mark')
    return dot


def bars(slide, x, y, w, items, bar_h=0.38, gap=0.2, label_w=2.3, size=11, prefix='Bar'):
    """가로 막대(100점 만점). items: [(이름, 점수, 작은 글씨, 색)] — 점수 글자는 반올림 정수 + '점'."""
    track = w - label_w - 1.25
    for i, (lab, v, small, color) in enumerate(items):
        yy = y + i * (bar_h + gap)
        text(slide, x, yy, label_w - 0.1, bar_h, [P(lab, size, True, DARK, line=1.0)], anchor=MSO_ANCHOR.MIDDLE,
             name='%s label %d' % (prefix, i + 1))
        box(slide, x + label_w, yy, track, bar_h, GREY, None, name='%s track %d' % (prefix, i + 1))
        bw = max(track * v / 100.0, 0.03)
        box(slide, x + label_w, yy, bw, bar_h, color, None, name='%s bar %d' % (prefix, i + 1))
        text(slide, x + label_w + track + 0.1, yy - 0.04, 1.15, bar_h + 0.08,
             [R(('%d점' % round(v), size + 3, True, color if color != GREY else DARK)),
              P(small, 8.5, False, MUTED, line=1.0)], anchor=MSO_ANCHOR.MIDDLE,
             name='%s value %d' % (prefix, i + 1))
    return y + len(items) * (bar_h + gap)
