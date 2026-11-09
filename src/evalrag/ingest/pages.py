"""PDF → 쪽 단위 글자·이미지. 도메인 무관.

- 검색 단위는 2차와 같이 '쪽'이다. 근거 채점도 (문서, 쪽) 단위라서 맞춘다.
- 쪽 이미지는 ④(그림 직접)·⑤(구조 추출)에서 쓴다. 쪽 전체 vs 그림 영역 확대 비교(강사 피드백)를 위해
  그림 영역 잘라내기(figure_crops)도 여기 둔다.
"""
from __future__ import annotations

from pathlib import Path

import pymupdf


def pdf_pages(path: str | Path, doc: str) -> list[tuple[str, int, str]]:
    """[(doc, 쪽 번호(1부터), 글자)]"""
    with pymupdf.open(path) as pdf:
        return [(doc, i + 1, p.get_text()) for i, p in enumerate(pdf)]


def page_image(path: str | Path, page: int, dpi: int = 110) -> bytes:
    """쪽 전체 PNG."""
    with pymupdf.open(path) as pdf:
        return pdf[page - 1].get_pixmap(dpi=dpi).tobytes("png")


def figure_crops(path: str | Path, page: int, dpi: int = 200, min_area: float = 0.03) -> list[bytes]:
    """쪽 안의 그림(삽입 이미지) 영역만 잘라 확대한 PNG 목록. 쪽 면적의 min_area 미만인 작은 그림은 뺀다."""
    with pymupdf.open(path) as pdf:
        p = pdf[page - 1]
        area = p.rect.width * p.rect.height
        out = []
        for info in p.get_image_info():
            r = pymupdf.Rect(info["bbox"])
            if r.width * r.height >= min_area * area:
                out.append(p.get_pixmap(dpi=dpi, clip=r).tobytes("png"))
        return out
