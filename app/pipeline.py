"""문항 하나를 구성(②c·⑤) 하나로 풀어 단계별 기록(Trace)을 낸다. 화면 코드 없음.

동결된 실행 경로를 그대로 쓴다 (새 프롬프트·새 규칙 없음):
- 검색: scripts/run_baseline.py main()과 같은 입력(개발 문서 3개 전체, pdf_pages_marked, 앞 8000자 임베딩)과 같은 Retriever.
  한 문항씩 검색해도 순위는 같다(Retriever.search는 검색어마다 따로 rank).
- 그림 항목: run_baseline.figure_stage (⑤는 색인 때 뽑아 둔 그래프 runs/W6/graphs/graph_v1_crop).
- 추출: prompts/extract_v1 + Prompt.build, qwen2.5:14b. 판정: run_baseline.answer_code → domains/audio/decide.py.
- 채점: evalrag.evaluate.risk.grade, 원인: evalrag.evaluate.causes.cause.
재생 모드는 같은 코드에 '네트워크 없는' Ollama를 넣는다: 캐시(cache/ollama.sqlite)에 있으면 그 응답, 없으면 CacheMiss.
"""
from __future__ import annotations

import sys
import threading
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import requests

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT, ROOT / "src", ROOT / "scripts"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import run_baseline  # noqa: E402  (scripts/run_baseline.py: answer_code, figure_stage, needs_figure)
from app import data  # noqa: E402
from domains.audio import decide as decide_mod  # noqa: E402
from domains.audio.decide import asked_device, read_items  # noqa: E402
from evalrag.evaluate.causes import cause  # noqa: E402
from evalrag.evaluate.risk import grade  # noqa: E402
from evalrag.generate.cache import Cache  # noqa: E402
from evalrag.generate.extract import filter_device, parse_items  # noqa: E402
from evalrag.generate.ollama import Ollama  # noqa: E402
from evalrag.generate.prompt import Prompt  # noqa: E402
from evalrag.ingest.pages import pdf_pages_marked  # noqa: E402
from evalrag.questions import Question  # noqa: E402
from evalrag.retrieve.search import Retriever  # noqa: E402

CACHE = ROOT / "cache" / "ollama.sqlite"


class CacheMiss(RuntimeError):
    """재생 모드에서 캐시에 없는 요청."""


class OfflineOllama(Ollama):
    """재생 모드: 캐시만 읽는다. 캐시에 없으면 서버를 부르지 않고 CacheMiss."""

    def _post(self, path, body):
        raise CacheMiss(f"캐시에 없는 요청 ({path}). 실시간 모드에서만 풀 수 있다")


def client(live: bool) -> Ollama:
    cache = Cache(data.check_path(CACHE))
    return Ollama(cache) if live else OfflineOllama(cache)


def ollama_up(host: str = "http://localhost:11434") -> bool:
    try:
        return requests.get(host + "/api/tags", timeout=1.5).ok
    except requests.RequestException:
        return False


@dataclass
class Index:
    pages: list            # [(doc, page, text)]
    text: dict             # (doc, page) → 글자
    tables: set            # 표가 있는 (doc, page)
    retriever: Retriever   # embed 없음 (검색어 임베딩은 부르는 쪽 Ollama로)


def build_index(oll: Ollama, rc: dict) -> Index:
    """run_baseline main()의 검색 준비와 같은 입력. 쪽 임베딩은 캐시에서 (재생 모드에서도 됨)."""
    pages, tbl = [], set()
    for d in data.dev_docs():
        p, t = pdf_pages_marked(data.doc_pdf(d), d)
        pages += p
        tbl |= t
    vecs = oll.embed(rc["emb"], [t[:8000] or " " for _, _, t in pages])
    return Index(pages, {(d, p): t for d, p, t in pages}, tbl, Retriever(pages, vecs, None, tbl))


@dataclass
class Hit:
    doc: str
    page: int
    rank: int
    bm25: float
    cosine: float
    table: bool


def search(ix: Index, oll: Ollama, rc: dict, text: str) -> list[Hit]:
    """상위 k쪽과 보조 점수(BM25·코사인). 순서는 Retriever.rank(RRF) 그대로."""
    qv = oll.embed(rc["emb"], [text])[0]
    r = ix.retriever
    top = r.rank(text, qv, rc["mode"])[: rc["k"]]
    bm = r.bm[None].scores(text)
    cos = r.vecs @ np.asarray(qv, dtype=np.float32)
    pos = {(d, p): i for i, (d, p, _) in enumerate(ix.pages)}
    return [Hit(d, p, k + 1, float(bm[pos[(d, p)]]), float(cos[pos[(d, p)]]), (d, p) in ix.tables)
            for k, (d, p) in enumerate(top)]


_LOCK = threading.Lock()


@contextmanager
def capture_conditions():
    """decide()가 만든 조건 객체(Quantity·Check)를 기록한다. 판정 코드는 바꾸지 않고 judge_all 호출만 엿본다."""
    rec: list = []
    orig = decide_mod.judge_all

    def spy(conds):
        rec.extend(conds)
        return orig(conds)

    with _LOCK:
        decide_mod.judge_all = spy
        try:
            yield rec
        finally:
            decide_mod.judge_all = orig


@dataclass
class Trace:
    qid: str
    config: str
    hits: list[Hit] = field(default_factory=list)
    system: str = ""
    user: str = ""
    raw: str = ""
    cached: bool = True
    items: list = field(default_factory=list)       # 14b가 적은 항목 (거르기 전)
    fig_items: list | None = None                   # ⑤: 그래프에서 계산한 그림 항목
    fig_rec: dict | None = None                     # ⑤: {page, graph, value}
    kept: list = field(default_factory=list)
    dropped: list = field(default_factory=list)
    conditions: list = field(default_factory=list)  # Quantity·Check
    label: str | None = None
    cat: str = ""
    cause: str | None = None
    error: str | None = None                        # 형식 오류 사유
    miss: str | None = None                         # 재생 모드 캐시 없음 / 실시간 호출 실패


def run(q: Question, name: str, ix: Index, oll: Ollama) -> Trace:
    cfg = data.config(name)
    rc = cfg["retrieval"]
    tr = Trace(q.qid, name)
    try:
        tr.hits = search(ix, oll, rc, q.text)
        ctx = [(h.doc, h.page, ix.text[(h.doc, h.page)]) for h in tr.hits]
        fig_items, fig_rec, _ = run_baseline.figure_stage(cfg.get("figure"), [q], [ctx], data.dev_docs(), oll, 0, data.DEV)
        tr.fig_items, tr.fig_rec = fig_items.get(q.qid), fig_rec.get(q.qid)
        tr.system, tr.user = Prompt(cfg["prompt"]).build(q.text, read_items(q), ctx)
        tr.raw, meta = oll.chat(cfg["model"], tr.system, tr.user)
    except CacheMiss as e:
        tr.miss = str(e)
        return tr
    except requests.RequestException as e:   # 실시간 모드: 모델 적재 중 500 등. 다시 누르면 된다
        tr.miss = f"Ollama 호출 실패: {e}"
        return tr
    tr.cached = meta["캐시"]
    items, _, _ = parse_items(tr.raw)
    tr.items = items or []
    with capture_conditions() as conds:
        label, evidence, values, tr.error, _, dropped = run_baseline.answer_code(q, tr.raw, tr.fig_items)
    tr.conditions, tr.dropped = list(conds), dropped
    all_items = [it for it in tr.items if it.name != decide_mod.FIG] + tr.fig_items if tr.fig_items is not None else tr.items
    tr.kept, _ = filter_device(all_items, asked_device(q))
    tr.label = label.value if label else None
    tr.cat = grade(q.gold, label, evidence, values)
    tr.cause = cause(tr.cat, q.gold, values, [(h.doc, h.page) for h in tr.hits], run_baseline.needs_figure(q),
                     code_judged=True, reads_figure=bool(cfg.get("figure")))
    return tr


def matches_stored(tr: Trace) -> dict | None:
    """저장된 실행 결과(runs/)와 같은가: {pred, cat, context} 각각. 저장된 행이 없으면 None."""
    row = data.stored_rows(tr.config).get(tr.qid)
    if row is None or tr.miss:
        return None
    return {"pred": row["pred"] == tr.label, "cat": row["cat"] == tr.cat,
            "context": [list(x) for x in row["context"]] == [[h.doc, h.page] for h in tr.hits]}
