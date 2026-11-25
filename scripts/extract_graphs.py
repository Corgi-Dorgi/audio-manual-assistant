"""6주차 ⑤: 개발 매뉴얼의 그림 쪽에서 신호 흐름도를 그래프 JSON으로 뽑는다(색인 때 1회). 이어서 그래프 추출 정확도를 잰다.

사용:  python scripts/extract_graphs.py [--crop] [--rep R] [--set dev|H1|H2|real] [--count]
  - --set: 세트(기본 dev). 문서·PDF·정답 truth 경로는 domains/audio/sets.py. H1·H2는 봉인 확인 뒤에만 (7주차)
  - --rep R: 반복 측정 번호(0 = 기본). 같은 요청을 새로 호출해 graph_v1[_crop]_repR에 따로 둔다 (7주차)
  - (a) 기본: 쪽 전체 이미지 한 장에서 그 쪽의 흐름도를 모두 뽑는다. (b) --crop: 그림 영역마다 잘라 3배 확대해 따로 뽑는다.
  - 결과: <그래프 폴더>/graph_v1[_crop]/<문서>.json  {쪽: [{device, title, chain, after}]}, _raw.json(모델 출력)
    그래프 폴더: dev는 runs/W6/graphs, H1·H2는 runs/W7_holdout/graphs/<세트>
  - 정확도: <그래프 폴더>/graph_v1[_crop]/accuracy.json, 표는 standard output.
    정답 그래프(그 세트의 truth.json)와 비교. 간선 = 본선 이웃 쌍 + (갈라지는 지점 앞 블록 → 송출). 탭 위치까지 맞아야 일치.
    양식(S1 글자·S2 기호·S3 선 종류)별로도 낸다 (점검표 5).
  - real(8주차 현실 확인): 원본 매뉴얼(sets.REAL_DOCS), 결과 runs/W8_real/graphs. 정답 그래프가 없어 정확도는 건너뛴다.
  - --count: 모델을 부르지 않고 그림 쪽·이미지 수(= 예상 호출 수)만 센다.
  - (8주차, real 전용) --only-retrieved <구성>: 문항(--questions, 기본 make_real_questions.py --dry 결과)을 그 구성의
    검색 설정으로 검색해(domains/audio/retrieved.py, run_baseline과 같은 검색) 상위 k쪽 합집합에서만 추출한다.
    동결된 ⑤는 검색된 쪽의 그래프만 쓰므로(figread.graph_item) 결과는 전체 추출과 같고 호출만 준다.
    검색 결과는 <출력>/_retrieved.json (report_real.py가 run_baseline의 context와 대조).
  - (8주차, real 전용, 사후 변형) --vector: 래스터 대신 벡터 그림 영역(figures.figure_vector_crops)을 잘라 graph_v1_vec에
    뽑는다 (configs/c5_graph_vec.json). 프롬프트는 graph_v1 그대로.
기본(dev)에서는 홀드아웃을 쓰지 않는다.
"""
import argparse
import json
import sys
import time
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

from domains.audio import sets  # noqa: E402
from domains.audio.figread import VLM, VLM_OPTS, _title_ok, parse_graphs  # noqa: E402
from evalrag.generate.cache import Cache  # noqa: E402
from evalrag.generate.extract import same_device  # noqa: E402
from evalrag.generate.ollama import Ollama  # noqa: E402
from evalrag.generate.prompt import Prompt  # noqa: E402
from evalrag.ingest.figures import figure_crops, figure_pages, figure_vector_crops  # noqa: E402


def set_docs(s):
    """[(문서, 폴더)] 문서 이름 순 (dev는 지금까지의 DEV_DOCS 순서와 같다)."""
    return sorted(sets.docs_for(s))


def edges(chain, after):
    up = [b.strip().upper() for b in chain]
    e = {(a, b) for a, b in zip(up, up[1:])}
    return e | {((v or "").strip().upper(), k.strip().upper()) for k, v in after.items()}


def accuracy(name, s="dev"):
    rows, by = [], defaultdict(lambda: defaultdict(int))
    for d, ddir in set_docs(s):
        truth = json.loads((ddir / "truth.json").read_text(encoding="utf-8"))
        got = json.loads((sets.graphs_base(s) / name / f"{d}.json").read_text(encoding="utf-8"))
        flows = {(m["model"], t): f for m in truth["maker"]["mixers"] for t, f in m["flows"].items()}
        for fig in truth["figures"]:
            f = flows[(fig["model"], fig["title"])]
            t_after = {s: f["chain"][k] for s, k in f["taps"].items()}
            te = edges(f["chain"], t_after)
            cand = [g for g in got.get(str(fig["page"]), [])
                    if same_device(f"{g['device']} {g['title']}", fig["model"]) and _title_ok(f"{g['device']} {g['title']}", fig["title"])]
            g = cand[0] if cand else None
            ge = edges(g["chain"], g["after"]) if g else set()
            taps_ok = sum(g is not None and (g["after"].get(s) or "").strip().upper() == b for s, b in t_after.items())
            r = {"doc": d, "figure": fig["key"], "style": fig["style"], "found": g is not None,
                 "tp": len(te & ge), "fn": len(te - ge), "fp": len(ge - te),
                 "chain_exact": bool(g) and [b.strip().upper() for b in g["chain"]] == f["chain"],
                 "taps_ok": taps_ok, "taps_n": len(t_after)}
            rows.append(r)
            for key in (fig["style"], "ALL"):
                for k in ("tp", "fn", "fp", "taps_ok", "taps_n"):
                    by[key][k] += r[k]
                by[key]["n"] += 1
                by[key]["found"] += r["found"]
                by[key]["chain_exact"] += r["chain_exact"]
    table = {}
    for k, v in sorted(by.items()):
        table[k] = {"figures": v["n"], "found": v["found"], "chain_exact": v["chain_exact"],
                    "recall": v["tp"] / (v["tp"] + v["fn"]) if v["tp"] + v["fn"] else None,
                    "precision": v["tp"] / (v["tp"] + v["fp"]) if v["tp"] + v["fp"] else None,
                    "tap_acc": v["taps_ok"] / v["taps_n"] if v["taps_n"] else None}
    return table, rows


def restrict(a, oll):
    """--only-retrieved: (문서 → 허용 쪽 집합, 기록). 없으면 (None, None)."""
    if not a.only_retrieved:
        return None, None
    from domains.audio.retrieved import page_union, retrieve
    from evalrag.questions import load
    cfg = json.loads((ROOT / "configs" / f"{a.only_retrieved}.json").read_text(encoding="utf-8"))
    qs = load(Path(a.questions))
    docs, tops = retrieve(cfg["retrieval"], qs, a.set, oll)
    allowed = page_union(tops)
    rec = {"config": a.only_retrieved, "retrieval": cfg["retrieval"], "questions": str(a.questions), "docs": docs,
           "pages": {d: sorted(v) for d, v in sorted(allowed.items())},
           "per_q": {q.qid: [[d, p] for d, p in t] for q, t in zip(qs, tops)}}
    return allowed, rec


def images(a, pdf, pages):
    """쪽 → 이미지 목록. pages(허용 쪽 집합)가 있으면 그 쪽만. 래스터 crop은 동결 함수 결과를 거른다(바이트 그대로)."""
    if a.vector:
        return figure_vector_crops(pdf, pages=pages)
    imgs = figure_crops(pdf) if a.crop else {k: [v] for k, v in figure_pages(pdf).items()}
    return imgs if pages is None else {k: v for k, v in imgs.items() if k in pages}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--prompt", default="graph_v1")
    ap.add_argument("--crop", action="store_true")
    ap.add_argument("--rep", type=int, default=0)
    ap.add_argument("--set", default="dev", choices=sets.ALL_SETS)
    ap.add_argument("--count", action="store_true")
    ap.add_argument("--only-retrieved", metavar="CONFIG")
    ap.add_argument("--questions", default=str(sets.REAL_OUT / "dry" / "real.jsonl"))
    ap.add_argument("--vector", action="store_true")
    a = ap.parse_args()
    if (a.only_retrieved or a.vector) and a.set != sets.REAL:
        sys.exit("--only-retrieved·--vector는 real 세트 전용이다 (개발·홀드아웃 결과는 동결 그대로)")
    if a.vector and a.crop:
        sys.exit("--vector와 --crop은 같이 쓰지 않는다")
    oll = Ollama(Cache(ROOT / "cache" / "ollama.sqlite"))
    allowed, rec = restrict(a, oll)
    if a.count:
        tot = 0
        for d, _ in set_docs(a.set):
            pages = None if allowed is None else allowed.get(d, set())
            imgs = images(a, sets.doc_pdf(a.set, d), pages)
            n = sum(len(v) for v in imgs.values())
            tot += n
            extra = "" if pages is None else f" (검색된 쪽 {len(pages)}: {sorted(pages)})"
            print(f"{d}: 그림 쪽 {len(imgs)} {sorted(imgs)}, 호출 {n}{extra}")
        print(f"합계 예상 호출 {tot} (캐시 제외 전)")
        return
    name = a.prompt + ("_vec" if a.vector else "_crop" if a.crop else "") + (f"_rep{a.rep}" if a.rep else "")
    p = Prompt(a.prompt)
    out = sets.graphs_base(a.set) / name
    out.mkdir(parents=True, exist_ok=True)
    if rec is not None:
        (out / "_retrieved.json").write_text(json.dumps(rec, ensure_ascii=False, indent=1), encoding="utf-8")
    t0, raws = time.time(), {}
    for d, ddir in set_docs(a.set):
        pdf = sets.doc_pdf(a.set, d)
        imgs = images(a, pdf, None if allowed is None else allowed.get(d, set()))
        res = {}
        for page, ims in sorted(imgs.items()):
            res[page] = []
            for j, im in enumerate(ims):
                text, meta = oll.chat(VLM, p.system, p.user.format(doc=d, page=page), images=[im], json_mode=True,
                                      options=VLM_OPTS, rep=a.rep)
                raws[f"{d}|{page}|{j}"] = text
                res[page] += parse_graphs(text)
                print(f"{d} p.{page}#{j}: {meta['초'] or 0:.1f}초 캐시={meta['캐시']}", flush=True)
        (out / f"{d}.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    (out / "_raw.json").write_text(json.dumps(raws, ensure_ascii=False, indent=1), encoding="utf-8")
    if a.set == sets.REAL:   # 실제 매뉴얼은 정답 그래프(truth.json)가 없다
        print(f"{time.time() - t0:.0f}초 (real: 그래프 정확도 계산 없음)")
        return
    table, rows = accuracy(name, a.set)
    (out / "accuracy.json").write_text(json.dumps({"table": table, "rows": rows}, ensure_ascii=False, indent=1),
                                       encoding="utf-8")
    print(f"{time.time() - t0:.0f}초")
    print("| 추출 | 양식 | 그림 | 찾음 | 본선 완전 일치 | 간선 재현율 | 간선 정밀도 | 탭 위치 정확도 |")
    print("|---|---|---|---|---|---|---|---|")
    for k, v in table.items():
        f = lambda x: "–" if x is None else f"{100 * x:.1f}"
        print(f"| {name} | {k} | {v['figures']} | {v['found']} | {v['chain_exact']} | {f(v['recall'])} | "
              f"{f(v['precision'])} | {f(v['tap_acc'])} |")


if __name__ == "__main__":
    main()
