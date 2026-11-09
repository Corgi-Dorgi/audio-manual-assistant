"""3주차: 이식한 검색(BM25·벡터·RRF)의 개발 세트 쪽 적중률. 모델 답변 없이 검색만 본다.

사용:  python scripts/retrieval_check.py   (Ollama 서버 + bge-m3 필요, 임베딩은 cache/ollama.sqlite에 캐시)
- 검색 범위: 개발 매뉴얼 3개 전체 (질문에 문서를 알려 주지 않음)
- 적중: 정답 근거 쪽 중 하나라도 상위 k에 있으면. 그림 적중: 정답 그림이 실린 쪽이 상위 k에 있으면 (F·TF)
- 결과: runs/W3_retrieval/summary.json · .md
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT))

from evalrag.generate.cache import Cache  # noqa: E402
from evalrag.generate.ollama import Ollama  # noqa: E402
from evalrag.ingest.pages import pdf_pages  # noqa: E402
from evalrag.questions import load  # noqa: E402

EMB = "bge-m3"
MODES = ["bm25", "dense", "hybrid", "hybrid-tbl"]
KS = [1, 3, 5]


def main():
    from evalrag.retrieve.search import Retriever
    qs = load(ROOT / "data" / "questions" / "dev.jsonl")
    docs = sorted({q.doc for q in qs})
    pages, table_pages, fig_pages = [], set(), {}
    for d in docs:
        pages += pdf_pages(ROOT / "data" / "virtual" / d / "manual.pdf", d)
        truth = json.loads((ROOT / "data" / "virtual" / d / "truth.json").read_text(encoding="utf-8"))
        table_pages |= {(d, p) for k, p in truth["anchors"].items() if "|flow|" not in k}
        fig_pages |= {(d, k): p for k, p in truth["anchors"].items() if "|flow|" in k}
    oll = Ollama(Cache(ROOT / "cache" / "ollama.sqlite"))
    vecs = oll.embed(EMB, [t[:8000] or " " for _, _, t in pages])
    r = Retriever(pages, vecs, lambda xs: oll.embed(EMB, xs), table_pages)

    def fig_page(q):
        model = q.meta["device"].split("|")[0]
        return (q.doc, fig_pages[(q.doc, f"{model}|flow|{q.meta['figure']}")])

    rows = {}
    for mode in MODES:
        tops = r.search([q.text for q in qs], mode=mode, k=max(KS))
        for t in ["ALL", "T", "F", "TF"]:
            sel = [(q, top) for q, top in zip(qs, tops) if t == "ALL" or q.qtype == t]
            row = {"n": len(sel)}
            for k in KS:
                row[f"hit@{k}"] = sum(bool(q.gold.pages & set(top[:k])) for q, top in sel) / len(sel)
                figs = [(q, top) for q, top in sel if q.qtype in ("F", "TF")]
                if figs:
                    row[f"fig@{k}"] = sum(fig_page(q) in top[:k] for q, top in figs) / len(figs)
                both = [(q, top) for q, top in sel if q.qtype == "TF"]
                if both:
                    row[f"all@{k}"] = sum(q.gold.pages <= set(top[:k]) for q, top in both) / len(both)
            rows[f"{mode}|{t}"] = row
    out = ROOT / "runs" / "W3_retrieval"
    out.mkdir(parents=True, exist_ok=True)
    (out / "summary.json").write_text(json.dumps({"pages": len(pages), "rows": rows}, indent=1), encoding="utf-8")
    md = ["| 방식 | 유형 | 문항 | " + " | ".join(f"적중@{k}" for k in KS) + " | 그림쪽@3 | 둘다@3 |",
          "|---" * (len(KS) + 5) + "|"]
    for key, row in rows.items():
        mode, t = key.split("|")
        md.append(f"| {mode} | {t} | {row['n']} | " + " | ".join(f"{row[f'hit@{k}']:.2f}" for k in KS)
                  + f" | {row.get('fig@3', float('nan')):.2f} | {row.get('all@3', float('nan')):.2f} |")
    (out / "summary.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print(f"쪽 {len(pages)}개, 문항 {len(qs)}개\n" + "\n".join(md))


if __name__ == "__main__":
    main()
