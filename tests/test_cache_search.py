"""캐시(같은 요청은 한 번만 호출, rep는 따로 저장)와 검색(BM25·RRF·문서 범위). Ollama 없이 돈다."""
import threading

import numpy as np

from evalrag.generate.cache import Cache
from evalrag.retrieve.search import BM25, Retriever, rrf, tokens


def test_cache_hits_and_rep(tmp_path):
    c = Cache(tmp_path / "c.sqlite")
    calls = []

    def fn():
        calls.append(1)
        return {"text": f"r{len(calls)}"}

    assert c.call("chat", {"m": 1}, fn) == ({"text": "r1"}, False)
    assert c.call("chat", {"m": 1}, fn) == ({"text": "r1"}, True)
    assert c.call("chat", {"m": 1}, fn, rep=1) == ({"text": "r2"}, False)   # 반복 측정은 새로 호출
    assert c.call("chat", {"m": 2}, fn)[1] is False
    assert len(calls) == 3 and len(c) == 3
    assert Cache(tmp_path / "c.sqlite").call("chat", {"m": 1}, fn)[1] is True   # 다시 열어도 남아 있음


def test_cache_concurrent_same_request_calls_once(tmp_path):
    c = Cache(tmp_path / "c.sqlite")
    calls = []
    gate = threading.Event()

    def fn():
        calls.append(1)
        gate.wait(1)
        return {"x": 1}

    ts = [threading.Thread(target=c.call, args=("chat", {"q": 1}, fn)) for _ in range(5)]
    for t in ts:
        t.start()
    gate.set()
    for t in ts:
        t.join()
    assert len(calls) == 1


def test_tokens():
    assert tokens("CA-M16X-1 의 AUX 2, 341.5 ms") == ["ca", "m16x", "1", "의", "aux", "2", "341.5", "ms"]


PAGES = [("a", 1, "CA-M16X-1 specifications aux buses 12"), ("a", 2, "Mono input channel signal flow"),
         ("b", 1, "HP-P48-2 routing IN 1 OUT 4"), ("b", 2, "HP-M24-1 specifications fx racks")]


def test_bm25_prefers_exact_model():
    s = BM25([t for _, _, t in PAGES]).scores("HP-P48-2 routing")
    assert int(np.argmax(s)) == 2


def test_rrf_combines():
    order = list(rrf([[0, 1, 2], [2, 1, 0]], 3))   # 1위+3위(0, 2)가 2위+2위(1)보다 높다
    assert order[-1] == 1
    assert list(rrf([[0, 1, 2], [0, 2, 1]], 3))[0] == 0


def test_retriever_modes_and_doc_scope():
    vecs = np.eye(4, dtype=np.float32)
    embed = lambda qs: [vecs[1] for _ in qs]           # noqa: E731 — 항상 2번 쪽과 가까운 가짜 임베딩
    r = Retriever(PAGES, vecs, embed, table_pages={("a", 1), ("b", 2)})
    assert r.search(["HP-P48-2 routing"], mode="bm25", k=1) == [[("b", 1)]]
    assert r.search(["anything"], mode="dense", k=1) == [[("a", 2)]]
    top = r.search(["HP-M24-1 fx racks"], mode="hybrid", k=2)[0]
    assert ("b", 2) in top
    assert all(d == "b" for d, _ in r.search(["CA-M16X-1"], mode="bm25", k=2, doc="b")[0])
    assert r.search(["specifications"], mode="hybrid-tbl", k=1)[0][0] in {("a", 1), ("b", 2)}
