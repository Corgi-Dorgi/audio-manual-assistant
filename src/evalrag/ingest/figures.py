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
