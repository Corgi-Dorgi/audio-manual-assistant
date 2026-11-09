"""쪽 검색: 키워드(BM25), 벡터(dense), 둘을 섞은 하이브리드(RRF). 2차 retrieval.py 이식. 도메인 무관.

  bm25  : Okapi BM25 (k1 = 1.5, b = 0.75). 모델명·파라미터 이름처럼 글자가 같아야 하는 검색에 강함
  dense : 쪽 임베딩과 검색어 임베딩의 코사인 유사도 (벡터는 정규화돼 있어야 함)
  hybrid: 두 순위를 Reciprocal Rank Fusion으로 합침. 점수 = Σ 1 / (60 + 순위)
  hybrid-tbl: hybrid + 표가 있는 쪽을 앞에 둔 세 번째 순위 (2차에서 값 검색이 설명 쪽에 끌려가는 것을 막은 방법)

2차와 달라진 점: 검색 범위를 문서 하나로 묶지 않아도 된다(doc=None이면 전체). 질문에 문서가 정해져 있지 않기 때문.
토큰에 한글 낱말도 넣었다(질문은 한글, 매뉴얼은 영어라 대부분 모델명·영어 낱말로 맞음).
"""
from __future__ import annotations

import math
import re
from collections import Counter
from typing import Callable

import numpy as np

TOKEN = re.compile(r"[a-z0-9]+(?:\.[0-9]+)?|[가-힣]+")
RRF_K = 60


def tokens(text: str) -> list[str]:
    return TOKEN.findall(text.lower())


class BM25:
    def __init__(self, texts: list[str], k1: float = 1.5, b: float = 0.75):
        self.k1, self.b = k1, b
        self.tf = [Counter(tokens(t)) for t in texts]
        self.len = [sum(c.values()) for c in self.tf]
        self.avg = sum(self.len) / max(len(self.len), 1) or 1.0
        df = Counter(w for c in self.tf for w in c)
        n = len(texts)
        self.idf = {w: math.log(1 + (n - d + 0.5) / (d + 0.5)) for w, d in df.items()}

    def scores(self, query: str) -> np.ndarray:
        out = np.zeros(len(self.tf))
        for w in set(tokens(query)):
            if w not in self.idf:
                continue
            for i, c in enumerate(self.tf):
                f = c.get(w, 0)
                if f:
                    norm = self.k1 * (1 - self.b + self.b * self.len[i] / self.avg)
                    out[i] += self.idf[w] * f * (self.k1 + 1) / (f + norm)
        return out


def rrf(rankings: list[list[int]], n: int) -> np.ndarray:
    score = np.zeros(n)
    for ranking in rankings:
        for r, j in enumerate(ranking):
            score[j] += 1 / (RRF_K + r + 1)
    return np.argsort(-score, kind="stable")


class Retriever:
    """pages: [(doc, page, text)], vecs: 쪽 임베딩(정규화, 없으면 dense 못 씀), embed: 검색어 목록 → 벡터,
    table_pages: 표가 있는 (doc, page) 집합 (hybrid-tbl)."""

    def __init__(self, pages, vecs=None, embed: Callable | None = None, table_pages=()):
        self.pages, self.vecs, self.embed = list(pages), vecs, embed
        self.table_pages = set(table_pages)
        self.idx: dict[str | None, list[int]] = {None: list(range(len(self.pages)))}
        for i, (d, _, _) in enumerate(self.pages):
            self.idx.setdefault(d, []).append(i)
        self.bm = {d: BM25([self.pages[i][2] for i in ix]) for d, ix in self.idx.items()}

    def rank(self, query: str, qvec=None, mode: str = "hybrid", doc: str | None = None) -> list[tuple[str, int]]:
        """(doc, page)를 점수 높은 순으로."""
        ix = self.idx[doc]
        bm = list(np.argsort(-self.bm[doc].scores(query), kind="stable"))
        if mode == "bm25":
            order = bm
        else:
            dense = list(np.argsort(-(self.vecs[ix] @ np.asarray(qvec, dtype=np.float32)), kind="stable"))
            if mode == "dense":
                order = dense
            else:
                rankings = [dense, bm]
                if mode == "hybrid-tbl":
                    is_tbl = [(self.pages[ix[j]][0], self.pages[ix[j]][1]) in self.table_pages for j in bm]
                    rankings.append([j for j, t in zip(bm, is_tbl) if t] + [j for j, t in zip(bm, is_tbl) if not t])
                order = list(rrf(rankings, len(ix)))
        return [(self.pages[ix[j]][0], self.pages[ix[j]][1]) for j in order]

    def search(self, queries: list[str], mode: str = "hybrid", k: int = 3, doc: str | None = None):
        """검색어별 상위 k쪽 목록."""
        qv = self.embed(queries) if mode != "bm25" else [None] * len(queries)
        return [self.rank(q, v, mode, doc)[:k] for q, v in zip(queries, qv)]
