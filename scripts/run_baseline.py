"""개발 300문항을 구성별로 풀고 채점한다. 4주차 ①(빈손)·②(글만 RAG), 5주차 ②c(글만 RAG + 코드 판정).

사용:  python scripts/run_baseline.py c1_none c2_text c2c_text [--limit N] [--rep R] [--set dev|H1|H2|real]
  - --set: 세트(기본 dev). 문항 data/questions/<세트>.jsonl, 매뉴얼·그래프·출력 경로는 domains/audio/sets.py.
    H1·H2는 봉인 확인 뒤에만 (7주차). 결과는 runs/W7_holdout/<세트>/<구성>/. ③c(캡션)는 dev 전용
    real(8주차 현실 확인): 원본 매뉴얼(sets.REAL_DOCS), 결과는 runs/W8_real/<구성>/ (scripts/report_real.py)
  - 판정 방식은 구성의 "judge": "llm"(모델이 라벨을 냄, ①·②) | "code"(모델은 {장비명, 값, 쪽}만 읽고 라벨은
    domains/audio/decide.py가 계산, ②c부터). 코드 판정에서는 질문한 장비와 이름이 다른 항목을 버린다.
  - 모든 구성에서 '근거로 적은 쪽에 질문 장비 이름이 있는가'를 지표로 남긴다 (②에서는 답을 바꾸지 않음)
  - 구성은 configs/<이름>.json. 프롬프트는 prompts/<prompt>.md (고정 파일)
  - 모델 응답은 cache/ollama.sqlite에 캐시. 같은 요청을 다시 돌리면 호출 없이 다시 채점만 한다 (2차 '캐시 재채점')
  - --rep R: 반복 측정 번호(0 = 기본). 같은 요청을 새로 호출해 흔들림을 잰다
  - 결과: runs/<구성의 run_dir, 기본 W4_baseline>/<구성>[_repR]/answers.jsonl, summary.json (dev)
  - 문항이 그림을 필요로 하는지(원인 분류의 '그림 필요')는 문항 메타에서 정한다: F 전부, TF 중 decided_by != table
기본(dev)에서는 홀드아웃을 쓰지 않는다.
"""
import argparse
import json
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

from domains.audio import sets  # noqa: E402
from domains.audio.decide import FIG, asked_device, decide, read_items  # noqa: E402
from evalrag.evaluate.causes import cause  # noqa: E402
from evalrag.generate.extract import filter_device, name_on_page, parse_items  # noqa: E402
from evalrag.evaluate.risk import aggregate, grade  # noqa: E402
from evalrag.generate.cache import Cache  # noqa: E402
from evalrag.generate.ollama import Ollama  # noqa: E402
from evalrag.generate.parse import parse_answer  # noqa: E402
from evalrag.generate.prompt import Prompt  # noqa: E402
from evalrag.ingest.pages import pdf_pages_marked  # noqa: E402
from evalrag.questions import load  # noqa: E402

NUM = re.compile(r"\d+(?:\.\d+)?")


def needs_figure(q) -> bool:
    return q.qtype == "F" or (q.qtype == "TF" and q.meta.get("decided_by") != "table")


def grounded(values: dict, ctx_text: str) -> tuple[int, int]:
    """보고한 값 중 발췌 글자에 숫자로 있는 것의 수 (2차 '근거 확인'을 지표로만 씀, 답은 바꾸지 않음)."""
    nums = {float(x) for x in NUM.findall(ctx_text.replace(",", ""))}
    return sum(v in nums for v, _ in values.values()), len(values)


def answer_code(q, raw, fig_items=None):
    """코드 판정: (라벨 또는 None, 근거, 값, 형식 오류 사유, 경고, 버린 항목).
    fig_items가 있으면(④c·⑤) 14b가 적은 그림 항목을 버리고 그림에서 읽은 항목으로 바꾼다."""
    items, err, warn = parse_items(raw)
    if items is None:
        return None, [], {}, err, warn, []
    if fig_items is not None:
        items = [it for it in items if it.name != FIG] + fig_items
    kept, dropped = filter_device(items, asked_device(q))
    d = decide(q, kept)
    return d.label, d.evidence, d.values, None, warn, dropped


def figure_stage(fig, qs, ctx, docs, oll, rep, s="dev"):
    """그림 항목: {qid: [Item]}, 기록 {qid: …}, 새 호출 수. fig = 구성의 "figure" (없으면 빈 결과)."""
    if not fig:
        return {}, {}, 0
    from domains.audio import figread
    items, recs, calls = {}, {}, 0
    if fig["mode"] == "graph":           # ⑤: 색인 때 뽑아 둔 그래프에서 코드가 계산 (scripts/extract_graphs.py)
        # 반복 측정이면 색인 때 그래프 추출도 같은 번호로 다시 한 것을 쓴다 (extract_graphs.py --rep)
        graphs = figread.load_graphs(fig["graphs"] + (f"_rep{rep}" if rep else ""), docs, sets.graphs_base(s))
        for q, c in zip(qs, ctx):
            if "fig" in q.meta:
                it, recs[q.qid] = figread.graph_item(q, graphs, [(d, p) for d, p, _ in c])
                items[q.qid] = [it] if it else []
        return items, recs, 0
    from evalrag.ingest.figures import figure_crops, figure_pages   # ④c: 검색된 그림 쪽 이미지를 비전 모델에 직접
    imgs = {}
    for d in docs:
        pdf = sets.doc_pdf(s, d)
        src = figure_crops(pdf) if fig["input"] == "crop" else {k: [v] for k, v in figure_pages(pdf).items()}
        imgs |= {(d, p): v for p, v in src.items()}
    prompt = Prompt(fig["prompt"])
    for i, (q, c) in enumerate(zip(qs, ctx)):
        if "fig" not in q.meta:
            continue
        ims = [(d, p, b) for d, p, _ in c for b in imgs.get((d, p), [])]
        if not ims:
            items[q.qid], recs[q.qid] = [], {"images": 0}
            continue
        system, user, bs = figread.figread_request(q, ims, prompt)
        raw, meta = oll.chat(figread.VLM, system, user, images=bs, options=figread.VLM_OPTS, rep=rep)
        calls += not meta["캐시"]
        items[q.qid] = figread.image_items(raw)
        recs[q.qid] = {"images": len(ims), "raw": raw, "sec": meta["초"], "in_tokens": meta["입력토큰"]}
        if len(recs) % 25 == 0:
            print(f"  그림 읽기 {len(recs)}  새 호출 {calls}", flush=True)
    return items, recs, calls


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("configs", nargs="+")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--rep", type=int, default=0)
    ap.add_argument("--set", default="dev", choices=sets.ALL_SETS)
    a = ap.parse_args()

    qs = load(sets.questions_path(a.set))
    if a.limit:
        qs = qs[:: max(1, len(qs) // a.limit)][: a.limit]
    docs = sorted({q.doc for q in qs})
    oll = Ollama(Cache(ROOT / "cache" / "ollama.sqlite"))

    for name in a.configs:
        cfg = json.loads((ROOT / "configs" / f"{name}.json").read_text(encoding="utf-8"))
        prompt = Prompt(cfg["prompt"])
        code = cfg.get("judge", "llm") == "code"
        ctx, text = [[] for _ in qs], {}
        rc = cfg["retrieval"]
        if rc:
            from evalrag.retrieve.search import Retriever
            pages, tbl = [], set()
            for d in docs:
                p, t = pdf_pages_marked(sets.doc_pdf(a.set, d), d)
                pages += p
                tbl |= t
            if rc.get("captions") and a.set != "dev":
                sys.exit("③c(캡션) 구성은 dev 전용이다")
            if rc.get("captions"):   # ③c: 그림 쪽 글자 뒤에 캡션을 붙여 색인·발췌 (scripts/caption_figures.py가 먼저 만듦)
                caps = {}
                for d in docs:
                    f = ROOT / "runs" / "W5" / "captions" / rc["captions"] / f"{d}.json"
                    caps |= {(d, int(k)): v for k, v in json.loads(f.read_text(encoding="utf-8")).items()}
                pages = [(d, p, t + (f"\n[그림 설명]\n{caps[(d, p)]}" if (d, p) in caps else "")) for d, p, t in pages]
            text = {(d, p): t for d, p, t in pages}
            vecs = oll.embed(rc["emb"], [t[:8000] or " " for _, _, t in pages])
            r = Retriever(pages, vecs, lambda xs: oll.embed(rc["emb"], xs), tbl)
            tops = r.search([q.text for q in qs], mode=rc["mode"], k=rc["k"])
            ctx = [[(d, p, text[(d, p)]) for d, p in top] for top in tops]

        out = sets.run_base(a.set, cfg.get("run_dir", "W4_baseline")) / (name + (f"_rep{a.rep}" if a.rep else ""))
        out.mkdir(parents=True, exist_ok=True)
        rows, t0, calls = [], time.time(), 0
        # 6주차 ④c·⑤: 그림 항목을 그림에서 읽는다. 비전 모델 호출을 14b 호출보다 먼저 몰아서 한다(모델 전환 줄이기)
        fig_items, fig_rec, fig_calls = figure_stage(cfg.get("figure"), qs, ctx, docs, oll, a.rep, a.set)
        calls += fig_calls
        reads_fig = bool(cfg.get("figure") or (rc or {}).get("captions"))
        for i, (q, c) in enumerate(zip(qs, ctx)):
            system, user = prompt.build(q.text, read_items(q) if code else q.values_needed, c)
            raw, meta = oll.chat(cfg["model"], system, user, rep=a.rep)
            calls += not meta["캐시"]
            if code:
                label, evidence, values, err, warn, dropped = answer_code(q, raw, fig_items.get(q.qid))
            else:
                ans = parse_answer(raw)
                label, evidence, values, err, warn, dropped = (ans.label, ans.evidence, ans.values,
                                                               ans.error, ans.warnings, [])
            cat = grade(q.gold, label, evidence, values)
            pages_in = [(d, p) for d, p, _ in c] if rc else None
            g_ok, g_n = grounded(values, "\n".join(t for _, _, t in c))
            dev = q.meta["device"].split("|")[0]
            on = [name_on_page(dev, text[(e.doc, e.page)]) for e in evidence if (e.doc, e.page) in text]
            rows.append({
                "qid": q.qid, "qtype": q.qtype, "family": q.family, "gold": q.gold.label.value,
                "pred": label.value if label else None, "cat": cat,
                "cause": cause(cat, q.gold, values, pages_in, needs_figure(q), code_judged=code,
                               reads_figure=reads_fig),
                "needs_figure": needs_figure(q), "context": pages_in,
                "values": {k: list(v) for k, v in values.items()},
                "evidence": [[e.doc, e.page, e.kind] for e in evidence],
                "grounded": [g_ok, g_n],
                # 근거 쪽에 질문 장비 이름이 [있음, 없음, 글자 없는 쪽]. ②에서는 지표로만 쓰고 답은 바꾸지 않는다
                "ev_device": [on.count(True), on.count(False), on.count(None)],
                "dropped": [[it.device, it.name, it.value] for it in dropped],
                "parse_error": err, "warnings": warn, "figure": fig_rec.get(q.qid),
                "in_tokens": meta["입력토큰"], "out_tokens": meta["출력토큰"], "sec": meta["초"], "raw": raw,
            })
            if (i + 1) % 25 == 0:
                print(f"[{name}] {i + 1}/{len(qs)}  새 호출 {calls}  {time.time() - t0:.0f}초", flush=True)

        with open(out / "answers.jsonl", "w", encoding="utf-8") as f:
            for row in rows:
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
        golds = [q.gold for q in qs]
        summ = {"config": cfg, "n": len(qs), "rep": a.rep, "new_calls": calls, "wall_sec": time.time() - t0,
                "max_in_tokens": max((r["in_tokens"] or 0) for r in rows), "by_type": {}}
        for t in ["ALL", "T", "F", "TF"]:
            idx = [i for i, q in enumerate(qs) if t == "ALL" or q.qtype == t]
            summ["by_type"][t] = aggregate([golds[i] for i in idx], [rows[i]["cat"] for i in idx])
        (out / "summary.json").write_text(json.dumps(summ, ensure_ascii=False, indent=1), encoding="utf-8")
        s = summ["by_type"]["ALL"]
        print(f"[{name}] 정답률 {s['accuracy']:.3f}  치명 {s['fatal']}  회피율 {s['avoid_rate']:.3f}  "
              f"형식 오류 {s['format_error']}  새 호출 {calls}  {summ['wall_sec']:.0f}초")


if __name__ == "__main__":
    main()
