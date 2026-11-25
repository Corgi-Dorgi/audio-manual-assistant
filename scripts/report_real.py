"""8주차 현실 확인 세트 결과표 (사전 등록 판정이 아님 — judge_prereg는 real에 쓰지 않는다).

사용:  python scripts/report_real.py [c5_graph_crop c2c_text] [--out runs/W8_real/report.md]
- 입력: run_baseline.py --set real 결과 runs/W8_real/<구성>/answers.jsonl, 문항 data/questions/real.jsonl
- 구성마다: 정답률, 95% Wilson 구간, 우연 50%(여부형), 회피율, 치명 수, kind별·제품별 정답률, 원인 분류,
  정답 그림 쪽 검색 비율(발췌 상위 3쪽에 정답 쪽이 있는가), ⑤ 그래프를 찾은 문항 수.
- 정답은 사람이 붙인 라벨(make_real_questions.py). 이 스크립트는 정답·결과를 바꾸지 않고 세기만 한다.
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


def table(title: str, groups: dict[str, dict]) -> list[str]:
    out = [f"| {title} | 문항 | 정답 | 정답률 | 95% 구간 | 회피 | 치명 |", "|---|---|---|---|---|---|---|"]
    for k, s in groups.items():
        ci = s["ci95"]
        out.append(f"| {k} | {s['n']} | {s['correct']} | {pct(s['accuracy'])} | "
                   f"{'–' if ci is None else f'{pct(ci[0])}–{pct(ci[1])}'} | {s['avoid']} | {s['fatal']} |")
    return out


def render(res: dict[str, dict], n_q: int) -> str:
    lines = ["# 8주차 현실 확인 세트 결과", "",
             f"- 문항 {n_q}개 (실제 매뉴얼 블록 다이어그램 F 문항, 정답 = 사람 라벨). 사전 등록 판정이 아니다 — 참고 측정.",
             "- 여부형(가능/불가)이라 우연 정답률은 50%. 회피율 분모는 전체 문항(정답에 판정 불가가 없다).", ""]
    head = ["| 구성 | 문항 | 정답률 | 95% 구간 | 우연 | 회피율 | 치명 | 정답 그림 쪽 검색 | ⑤ 그래프 찾음 |",
            "|---|---|---|---|---|---|---|---|---|"]
    for name, r in res.items():
        s, ci = r["all"], r["all"]["ci95"]
        head.append(f"| {name} | {s['n']} | {pct(s['accuracy'])} | "
                    f"{'–' if ci is None else f'{pct(ci[0])}–{pct(ci[1])}'} | 50% | {pct(r['avoid_rate'])} | "
                    f"{s['fatal']} | {r['retrieved']}/{s['n']} | {'–' if r['graph_found'] is None else r['graph_found']} |")
    lines += head + [""]
    for name, r in res.items():
        lines += [f"## {name}", ""] + table("kind", r["kind"]) + [""] + table("제품", r["product"]) + [""]
        lines += table("정답 라벨", r["gold"]) + [""]
        lines += ["| 원인 (오답) | 건수 |", "|---|---|"] + [f"| {k} | {v} |" for k, v in r["causes"].items()] + [""]
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("configs", nargs="*", default=["c5_graph_crop", "c2c_text"])
    ap.add_argument("--out", default=str(sets.REAL_OUT / "report.md"))
    a = ap.parse_args()
    qs = {q.qid: q for q in load(sets.questions_path(sets.REAL))}
    res = {}
    for name in a.configs:
        f = sets.run_base(sets.REAL, "") / name / "answers.jsonl"
        rows = [json.loads(x) for x in f.read_text(encoding="utf-8").splitlines() if x.strip()]
        if {r["qid"] for r in rows} != set(qs):
            sys.exit(f"{name}: 결과 문항과 real.jsonl 문항이 다르다 (문항을 바꿨으면 run_baseline을 다시 돌릴 것)")
        res[name] = summarize(rows, qs)
    md = render(res, len(qs))
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(md, encoding="utf-8")
    (out.with_suffix(".json")).write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print(md)


if __name__ == "__main__":
    main()
