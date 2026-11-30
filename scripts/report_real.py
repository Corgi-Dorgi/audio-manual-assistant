"""8주차 현실 확인 세트 결과표 (사전 등록 판정이 아님 — judge_prereg는 real에 쓰지 않는다).

사용:  python scripts/report_real.py [c2c_text c5_graph_crop c5_graph_vec] [--out runs/W8_real/report.md]
- 구성의 desc가 '사후 변형'으로 시작하면(c5_graph_vec, 벡터 그림 어댑터) 표에 '(사후 변형)'을 붙인다. 공식은 c2c_text·c5_graph_crop.
- 그래프를 검색된 쪽에서만 뽑았으면(extract_graphs.py --only-retrieved) 그 검색 결과(_retrieved.json)와
  run_baseline의 발췌 쪽(context)이 문항마다 같은지 대조해 적는다. 다르면 그래프가 빠졌을 수 있으니 다시 뽑을 것.
- 입력: run_baseline.py --set real 결과 runs/W8_real/<구성>/answers.jsonl, 문항 data/questions/real.jsonl
- 구성마다: 정답률, 95% Wilson 구간, 우연 50%(여부형), 회피율, 치명 수, kind별·제품별 정답률, 원인 분류,
  정답 그림 쪽 검색 비율(발췌 상위 3쪽에 정답 쪽이 있는가), ⑤ 그래프를 찾은 문항 수.
- 정답은 라벨 시트의 label 칸(make_real_questions.py). 라벨 출처는 --label-note로 표에 적는다(2026-11-30 추가: 최빈 기준선, 라벨 출처 문구). 이 스크립트는 정답·결과를 바꾸지 않고 세기만 한다.
"""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

from domains.audio import sets  # noqa: E402
from evalrag.evaluate.prereg import is_correct, is_fatal, wilson  # noqa: E402
from evalrag.evaluate.causes import CAUSES  # noqa: E402
from evalrag.evaluate.risk import AVOID  # noqa: E402
from evalrag.questions import load  # noqa: E402


def pct(x):
    return "–" if x is None else f"{100 * x:.1f}%"


def stats(rows: list[dict]) -> dict:
    n = len(rows)
    k = sum(is_correct(r["cat"]) for r in rows)
    return {"n": n, "correct": k, "accuracy": k / n if n else None, "ci95": wilson(k, n),
            "avoid": sum(r["cat"] == AVOID for r in rows), "fatal": sum(is_fatal(r["cat"]) for r in rows)}


def group(rows: list[dict], key) -> dict[str, dict]:
    out = {}
    for r in rows:
        out.setdefault(key(r), []).append(r)
    return {k: stats(v) for k, v in sorted(out.items())}


def summarize(rows: list[dict], qs: dict) -> dict:
    for r in rows:
        q = qs[r["qid"]]
        r["_kind"], r["_product"] = q.family.split(".")[-1], q.meta.get("product", q.doc)
        r["_retrieved"] = bool(q.gold.pages & {tuple(x) for x in (r.get("context") or [])})
    s = stats(rows)
    causes = {c: sum(r.get("cause") == c for r in rows) for c in CAUSES}
    fig = [r.get("figure") for r in rows]
    return {"all": s, "chance": 0.5, "avoid_rate": s["avoid"] / s["n"] if s["n"] else None,
            "kind": group(rows, lambda r: r["_kind"]), "product": group(rows, lambda r: r["_product"]),
            "gold": group(rows, lambda r: r["gold"]),
            "causes": {k: v for k, v in causes.items() if v},
            "retrieved": sum(r["_retrieved"] for r in rows),
            "graph_found": sum(bool(f and f.get("page")) for f in fig) if any(f is not None for f in fig) else None}


def post_hoc(cfg: dict) -> bool:
    return cfg.get("desc", "").startswith("사후 변형")


def retrieval_check(rows: list[dict], cfg: dict) -> dict | None:
    """⑤ 그래프 추출 범위(_retrieved.json)와 이번 실행의 발췌 쪽 대조. 범위 제한 없이 뽑았으면 None."""
    fig = cfg.get("figure") or {}
    if fig.get("mode") != "graph":
        return None
    f = sets.graphs_base(sets.REAL) / fig["graphs"] / "_retrieved.json"
    if not f.exists():
        return None
    rec = json.loads(f.read_text(encoding="utf-8"))
    pages = {(d, p) for d, ps in rec["pages"].items() for p in ps}
    same = outside = 0
    for r in rows:
        ctx = [tuple(x) for x in (r.get("context") or [])]
        same += [list(x) for x in ctx] == rec["per_q"].get(r["qid"])
        outside += any(x not in pages for x in ctx)
    return {"rows": len(rows), "same_as_extract": same, "outside_extracted_pages": outside}


def table(title: str, groups: dict[str, dict]) -> list[str]:
    out = [f"| {title} | 문항 | 정답 | 정답률 | 95% 구간 | 회피 | 치명 |", "|---|---|---|---|---|---|---|"]
    for k, s in groups.items():
        ci = s["ci95"]
        out.append(f"| {k} | {s['n']} | {s['correct']} | {pct(s['accuracy'])} | "
                   f"{'–' if ci is None else f'{pct(ci[0])}–{pct(ci[1])}'} | {s['avoid']} | {s['fatal']} |")
    return out


def render(res: dict[str, dict], n_q: int, label_note: str = "정답 = 라벨 시트의 label 칸",
           gold_dist: dict[str, int] | None = None) -> str:
    lines = ["# 8주차 현실 확인 세트 결과", "",
             f"- 문항 {n_q}개 (실제 매뉴얼 블록 다이어그램 F 문항). 사전 등록 판정이 아니다 — 참고 측정.",
             f"- **{label_note}**",
             "- 여부형(가능/불가)이라 우연 정답률은 50%. 회피율 분모는 전체 문항(정답에 판정 불가가 없다)."]
    if gold_dist:
        top, k = max(gold_dist.items(), key=lambda x: x[1])
        lines.append(f"- 정답 분포 {gold_dist} → 최빈 기준선(항상 '{top}') {pct(k / n_q)}.")
    lines.append("")
    head = ["| 구성 | 문항 | 정답률 | 95% 구간 | 우연 | 회피율 | 치명 | 정답 그림 쪽 검색 | ⑤ 그래프 찾음 |",
            "|---|---|---|---|---|---|---|---|---|"]
    for name, r in res.items():
        s, ci = r["all"], r["all"]["ci95"]
        head.append(f"| {name}{' (사후 변형)' if r.get('post_hoc') else ''} | {s['n']} | {pct(s['accuracy'])} | "
                    f"{'–' if ci is None else f'{pct(ci[0])}–{pct(ci[1])}'} | 50% | {pct(r['avoid_rate'])} | "
                    f"{s['fatal']} | {r['retrieved']}/{s['n']} | {'–' if r['graph_found'] is None else r['graph_found']} |")
    lines += head + [""]
    if any(r.get("post_hoc") for r in res.values()):
        lines += ["- (사후 변형) = 홀드아웃 이후 8주차에 더한 벡터 그림 어댑터(configs/c5_graph_vec.json). 동결된 ⑤가 아니다 — "
                  "'그림을 볼 수 있다면 구조 추출이 통하는가'를 보는 보충 실험.", ""]
    for name, r in res.items():
        c = r.get("retrieval_check")
        if c:
            ok = c["same_as_extract"] == c["rows"] and not c["outside_extracted_pages"]
            lines.append(f"- {name}: 그래프 추출 범위 대조 — 발췌 쪽이 추출 때 검색과 같은 문항 {c['same_as_extract']}/{c['rows']}, "
                         f"추출 범위 밖 쪽을 쓴 문항 {c['outside_extracted_pages']}" + ("" if ok else " **← 다시 뽑을 것**"))
    lines.append("")
    for name, r in res.items():
        lines += [f"## {name}", ""] + table("kind", r["kind"]) + [""] + table("제품", r["product"]) + [""]
        lines += table("정답 라벨", r["gold"]) + [""]
        lines += ["| 원인 (오답) | 건수 |", "|---|---|"] + [f"| {k} | {v} |" for k, v in r["causes"].items()] + [""]
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("configs", nargs="*", default=["c2c_text", "c5_graph_crop", "c5_graph_vec"])
    ap.add_argument("--out", default=str(sets.REAL_OUT / "report.md"))
    ap.add_argument("--label-note", default="정답 = 라벨 시트(data/real_check/label_sheet.csv)의 label 칸")
    a = ap.parse_args()
    qs = {q.qid: q for q in load(sets.questions_path(sets.REAL))}
    res = {}
    for name in a.configs:
        f = sets.run_base(sets.REAL, "") / name / "answers.jsonl"
        rows = [json.loads(x) for x in f.read_text(encoding="utf-8").splitlines() if x.strip()]
        if {r["qid"] for r in rows} != set(qs):
            sys.exit(f"{name}: 결과 문항과 real.jsonl 문항이 다르다 (문항을 바꿨으면 run_baseline을 다시 돌릴 것)")
        cfg = json.loads((ROOT / "configs" / f"{name}.json").read_text(encoding="utf-8"))
        res[name] = summarize(rows, qs) | {"post_hoc": post_hoc(cfg), "retrieval_check": retrieval_check(rows, cfg)}
    gold_dist = {}
    for q in qs.values():
        gold_dist[q.gold.label.value] = gold_dist.get(q.gold.label.value, 0) + 1
    md = render(res, len(qs), a.label_note, gold_dist)
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(md, encoding="utf-8")
    (out.with_suffix(".json")).write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print(md)


if __name__ == "__main__":
    main()
