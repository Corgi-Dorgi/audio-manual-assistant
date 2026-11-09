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


def pdf_pages_marked(path: str | Path, doc: str) -> tuple[list[tuple[str, int, str]], set[tuple[str, int]]]:
    """구성 ②용 쪽 글자: 표 안의 줄은 칸을 ' | '로 이어 한 줄로 만든다 (2차의 '표 열 표시').

    표가 있는 쪽은 PDF에서 직접 찾는다(pymupdf find_tables). 정답 파일(truth.json)은 보지 않는다.
    반환: ([(doc, 쪽, 글자)], 표가 있는 (doc, 쪽) 집합)
    """
    out, tbl = [], set()
    with pymupdf.open(path) as pdf:
        for i, p in enumerate(pdf):
            boxes = [pymupdf.Rect(t.bbox) for t in p.find_tables().tables]
            if boxes:
                tbl.add((doc, i + 1))
            lines = []
            for b in p.get_text("blocks", sort=True):
                text = b[4].strip()
                if not text:
                    continue
                r = pymupdf.Rect(b[:4])
                in_tbl = any(box.intersects(r) and (box & r).get_area() >= 0.5 * r.get_area() for box in boxes)
                lines.append("| " + " | ".join(s.strip() for s in text.split("\n")) + " |" if in_tbl
                             else " ".join(text.split("\n")))
            out.append((doc, i + 1, "\n".join(lines)))
    return out, tbl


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
