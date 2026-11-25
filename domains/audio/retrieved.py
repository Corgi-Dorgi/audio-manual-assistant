"""8주차 현실 확인: 문항을 구성의 검색 설정으로 검색해 상위 k쪽을 낸다 (그래프 추출 범위를 검색된 쪽으로 줄이는 데 씀).

- scripts/run_baseline.py main()의 검색 단계와 같은 입력·같은 Retriever·같은 순서다(그 코드는 동결이라 고치지 않고 옮겨 적음):
  문서 = 문항의 doc 집합(이름 순), 쪽 글자 = pdf_pages_marked, 임베딩 입력 = 글자 앞 8000자(빈 쪽은 " "),
  Retriever(pages, vecs, embed, 표 쪽) → search(문항 문장, mode, k).
- ③c(캡션) 구성은 받지 않는다(dev 전용).
- run_baseline 결과와 같은지는 report_real.py가 answers.jsonl의 context와 _retrieved.json을 대조해 확인한다.
"""
from __future__ import annotations

from domains.audio import sets
from evalrag.ingest.pages import pdf_pages_marked
from evalrag.retrieve.search import Retriever


def retrieve(rc: dict, qs, s: str, oll) -> tuple[list[str], list[list[tuple[str, int]]]]:
    """(문서 목록, 문항별 상위 k쪽 [(doc, page)]). rc = 구성의 "retrieval"."""
    if not rc:
        raise ValueError("검색이 없는 구성이다")
    if rc.get("captions"):
        raise ValueError("③c(캡션) 구성은 dev 전용이다")
    docs = sorted({q.doc for q in qs})
    pages, tbl = [], set()
    for d in docs:
        p, t = pdf_pages_marked(sets.doc_pdf(s, d), d)
        pages += p
        tbl |= t
    vecs = oll.embed(rc["emb"], [t[:8000] or " " for _, _, t in pages])
    r = Retriever(pages, vecs, lambda xs: oll.embed(rc["emb"], xs), tbl)
    tops = r.search([q.text for q in qs], mode=rc["mode"], k=rc["k"])
    return docs, [[(d, p) for d, p in top] for top in tops]


def page_union(tops: list[list[tuple[str, int]]]) -> dict[str, set[int]]:
    """문서 → 검색된 쪽 집합."""
    out: dict[str, set[int]] = {}
    for top in tops:
        for d, p in top:
            out.setdefault(d, set()).add(int(p))
    return out
