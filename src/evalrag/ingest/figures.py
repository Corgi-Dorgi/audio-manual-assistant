"""그림이 있는 쪽을 찾아 이미지로 만든다 (③c 캡션, ④c 직접 입력용). 도메인 무관.

- 그림 쪽 = PDF에 이미지가 들어 있는 쪽 (pymupdf get_image_info). 정답 파일(truth.json)은 보지 않는다.
- (a) 쪽 전체: 쪽을 dpi로 렌더링한 PNG 하나.
- (b) 그림 영역 확대: 이미지마다 그 영역만 잘라 zoom 배로 렌더링한 PNG (계획서 2.3 입력 방식 비교).
"""
from __future__ import annotations

from pathlib import Path

import pymupdf


def figure_pages(pdf: Path, dpi: int = 150) -> dict[int, bytes]:
    """쪽 번호(1부터) → 쪽 전체 PNG. 이미지가 없는 쪽은 뺀다."""
    out = {}
    with pymupdf.open(pdf) as doc:
        for i, page in enumerate(doc):
            if page.get_image_info():
                out[i + 1] = page.get_pixmap(dpi=dpi).tobytes("png")
    return out


def figure_crops(pdf: Path, zoom: float = 3.0, pad: float = 6.0) -> dict[int, list[bytes]]:
    """쪽 번호 → 그 쪽 이미지 영역마다 잘라 확대한 PNG 목록."""
    out = {}
    with pymupdf.open(pdf) as doc:
        for i, page in enumerate(doc):
            crops = []
            for info in page.get_image_info():
                r = pymupdf.Rect(info["bbox"]) + (-pad, -pad, pad, pad)
                crops.append(page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), clip=r & page.rect).tobytes("png"))
            if crops:
                out[i + 1] = crops
    return out


# ---------- 8주차 보충(사후 변형): 벡터 그림 어댑터 ----------
# 위의 두 함수(동결)는 래스터 이미지만 그림으로 본다. 실제 매뉴얼의 블록 다이어그램은 선·상자(벡터 경로)로만 그려져 있어
# 잡히지 않는다. 아래 함수는 현실 확인 보충 실험(configs/c5_graph_vec.json) 전용이며 동결된 구성은 쓰지 않는다.
# 규칙 (쪽 번호·문서 이름을 보지 않는다):
#   1. 쪽의 벡터 경로(page.get_drawings())에서 쪽 넓이의 big 배를 넘는 것(배경·테두리)은 뺀다.
#   2. 경로의 영역을 gap/2만큼 넓혀 cell 크기 격자에 칠하고, 이어진 덩어리를 그림 후보로 본다(gap 안의 경로는 한 덩어리).
#   3. 경로가 min_objects개 이상인 덩어리만 그림으로 본다. 표 테두리(실제 매뉴얼 표 쪽 경로 ≤ 223개, 가상 매뉴얼 ≤ 19개)는
#      걸리지 않고, 실제 매뉴얼 블록 다이어그램 쪽(927~27,735개)은 걸린다 (2026-11-25 측정, 문턱 = 표 최대의 약 2배).
#   4. 덩어리 영역 + pad를 zoom 배(기본 3, 기존 crop과 같다)로 렌더링하되, 긴 변이 max_side px를 넘으면 긴 변이
#      max_side가 되게 배율을 줄인다 (비전 모델 입력 크기 제한).
VEC_MIN_OBJECTS = 400
VEC_GAP = 12.0
VEC_CELL = 3.0
VEC_BIG = 0.5
VEC_MAX_SIDE = 2000


def _components(mask) -> tuple[list[list[int]], dict]:
    """2차원 bool 격자의 4-이웃 연결 덩어리. (덩어리 번호 격자(list of list, -1 = 빈 칸), {번호: 칸 수})."""
    h, w = len(mask), len(mask[0]) if mask else 0
    lab = [[-1] * w for _ in range(h)]
    sizes, n = {}, 0
    for y in range(h):
        for x in range(w):
            if not mask[y][x] or lab[y][x] >= 0:
                continue
            stack, lab[y][x], cnt = [(y, x)], n, 0
            while stack:
                cy, cx = stack.pop()
                cnt += 1
                for ny, nx in ((cy - 1, cx), (cy + 1, cx), (cy, cx - 1), (cy, cx + 1)):
                    if 0 <= ny < h and 0 <= nx < w and mask[ny][nx] and lab[ny][nx] < 0:
                        lab[ny][nx] = n
                        stack.append((ny, nx))
            sizes[n], n = cnt, n + 1
    return lab, sizes


def vector_regions(page, min_objects: int = VEC_MIN_OBJECTS, gap: float = VEC_GAP, cell: float = VEC_CELL,
                   big: float = VEC_BIG) -> list[tuple["pymupdf.Rect", int]]:
    """쪽의 벡터 그림 영역 [(영역, 경로 수)], 위에서 아래·왼쪽에서 오른쪽 순."""
    pr = page.rect
    rects = [pymupdf.Rect(d["rect"]) & pr for d in page.get_drawings()]
    # 가로·세로선은 넓이가 0이라 is_empty지만 그림의 일부다. 넓이·길이가 모두 0인 것만 뺀다
    rects = [r for r in rects if (r.width > 0 or r.height > 0) and r.width * r.height <= big * pr.width * pr.height]
    if len(rects) < min_objects:
        return []
    w, h = int(pr.width / cell) + 1, int(pr.height / cell) + 1
    mask = [[False] * w for _ in range(h)]
    half = gap / 2
    for r in rects:
        x0, y0 = max(0, int((r.x0 - pr.x0 - half) / cell)), max(0, int((r.y0 - pr.y0 - half) / cell))
        x1, y1 = min(w - 1, int((r.x1 - pr.x0 + half) / cell)), min(h - 1, int((r.y1 - pr.y0 + half) / cell))
        for y in range(y0, y1 + 1):
            row = mask[y]
            for x in range(x0, x1 + 1):
                row[x] = True
    lab, _ = _components(mask)
    groups: dict[int, list] = {}
    for r in rects:
        cx = min(w - 1, max(0, int(((r.x0 + r.x1) / 2 - pr.x0) / cell)))
        cy = min(h - 1, max(0, int(((r.y0 + r.y1) / 2 - pr.y0) / cell)))
        groups.setdefault(lab[cy][cx], []).append(r)
    out = []
    for k, rs in groups.items():
        if k < 0 or len(rs) < min_objects:
            continue
        box = pymupdf.Rect(rs[0])
        for r in rs[1:]:
            box |= r
        out.append((box, len(rs)))
    return sorted(out, key=lambda t: (round(t[0].y0), round(t[0].x0)))


def vector_zoom(rect, zoom: float = 3.0, max_side: int = VEC_MAX_SIDE) -> float:
    """렌더링 배율: 기본 zoom, 긴 변이 max_side px를 넘으면 max_side에 맞게 줄인다."""
    side = max(rect.width, rect.height)
    return min(zoom, max_side / side) if side else zoom


def with_text(page, box, gap: float = VEC_GAP):
    """그림 영역에 닿거나 gap 안에 있는 글자 줄까지 넓힌 영역 (그림 밖으로 붙은 이름표가 잘리지 않게)과
    그 안 글자의 주된 방향 각도(0 = 가로, 90·270 = 세로로 돌린 글자). 영역 안 글자가 없으면 0."""
    near = box + (-gap, -gap, gap, gap)
    out, by_dir = pymupdf.Rect(box), {}
    for b in page.get_text("dict")["blocks"]:
        for ln in b.get("lines", []):
            r = pymupdf.Rect(ln["bbox"])
            if not r.intersects(near):
                continue
            out |= r
            dx, dy = ln["dir"]
            ang = 0 if abs(dx) >= abs(dy) else (90 if dy < 0 else 270)   # dy<0: 아래에서 위로 읽는 글자
            by_dir[ang] = by_dir.get(ang, 0) + sum(len(s["text"]) for s in ln["spans"])
    return out, max(by_dir, key=by_dir.get) if by_dir else 0


def figure_vector_crops(pdf: Path, zoom: float = 3.0, pad: float = 6.0, pages: set[int] | None = None,
                        max_side: int = VEC_MAX_SIDE, **rule) -> dict[int, list[bytes]]:
    """쪽 번호 → 그 쪽 벡터 그림 영역마다 잘라 렌더링한 PNG 목록. pages가 있으면 그 쪽(1부터)만 본다.
    영역은 붙은 글자 줄까지 넓히고(with_text), 영역 안 글자가 주로 세로이면 글자가 가로가 되게 돌려 렌더링한다.
    rule: vector_regions의 문턱값(min_objects·gap·cell·big)."""
    out = {}
    with pymupdf.open(pdf) as doc:
        for i, page in enumerate(doc):
            if pages is not None and i + 1 not in pages:
                continue
            crops = []
            for box, _ in vector_regions(page, **rule):
                box, ang = with_text(page, box, rule.get("gap", VEC_GAP))
                r = (box + (-pad, -pad, pad, pad)) & page.rect
                z = vector_zoom(r, zoom, max_side)
                m = pymupdf.Matrix(z, z).prerotate(ang)
                crops.append(page.get_pixmap(matrix=m, clip=r).tobytes("png"))
            if crops:
                out[i + 1] = crops
    return out
