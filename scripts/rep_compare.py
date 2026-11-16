"""7주차 반복 측정 비교: 같은 구성을 --rep 0(기본)과 --rep R로 실행한 결과를 문항마다 맞대 흔들림 폭을 잰다.

사용:  python scripts/rep_compare.py c2_text c2c_text c5_graph_crop [--rep 1] [--graphs graph_v1_crop]
  - 구성마다: 전체·유형별 정답률과 치명 건수(rep0, repR), 답 라벨이 바뀐 문항 수, 정답↔오답이 뒤집힌 문항 수
  - --graphs: 그래프 추출 정확도(accuracy.json)도 rep0과 repR을 나란히, 그림마다 추출 결과가 같은지
  - 결과: runs/W7/rep_compare.md, rep_compare.json
"""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TYPES = ["ALL", "T", "F", "TF"]


def run_dir(name, rep):
    cfg = json.loads((ROOT / "configs" / f"{name}.json").read_text(encoding="utf-8"))
    return ROOT / "runs" / cfg.get("run_dir", "W4_baseline") / (name + (f"_rep{rep}" if rep else ""))


def rows(d):
    return {r["qid"]: r for r in map(json.loads, (d / "answers.jsonl").read_text(encoding="utf-8").splitlines())}


def compare(name, rep):
    a, b = rows(run_dir(name, 0)), rows(run_dir(name, rep))
    sa = json.loads((run_dir(name, 0) / "summary.json").read_text(encoding="utf-8"))["by_type"]
    sb = json.loads((run_dir(name, rep) / "summary.json").read_text(encoding="utf-8"))["by_type"]
    ok = lambda r: r["pred"] == r["gold"]
    fatal = lambda r: r["cat"].startswith("치명")      # '치명', '치명(근거 오류)'
    out = {"name": name, "by_type": {}}
    for t in TYPES:
        ids = [q for q in a if t == "ALL" or a[q]["qtype"] == t]
        out["by_type"][t] = {
            "n": len(ids), "acc0": sa[t]["accuracy"], "acc1": sb[t]["accuracy"],
            "fatal0": sa[t]["fatal"], "fatal1": sb[t]["fatal"],
            "label_changed": sum(a[q]["pred"] != b[q]["pred"] for q in ids),
            "raw_changed": sum(a[q]["raw"] != b[q]["raw"] for q in ids),
            "flip_to_wrong": sum(ok(a[q]) and not ok(b[q]) for q in ids),
            "flip_to_right": sum(not ok(a[q]) and ok(b[q]) for q in ids),
            "fatal_only0": sorted(q for q in ids if fatal(a[q]) and not fatal(b[q])),
            "fatal_only1": sorted(q for q in ids if fatal(b[q]) and not fatal(a[q])),
        }
    return out


def graphs(name, rep):
    base = ROOT / "runs" / "W6" / "graphs"
    acc0 = json.loads((base / name / "accuracy.json").read_text(encoding="utf-8"))
    acc1 = json.loads((base / f"{name}_rep{rep}" / "accuracy.json").read_text(encoding="utf-8"))
    same = 0
    for d in ["brisa_sonics", "corvane_audio", "hollin_pro"]:
        g0 = json.loads((base / name / f"{d}.json").read_text(encoding="utf-8"))
        g1 = json.loads((base / f"{name}_rep{rep}" / f"{d}.json").read_text(encoding="utf-8"))
        same += sum(g0.get(p) == g1.get(p) for p in set(g0) | set(g1))
    pages = sum(len(json.loads((base / name / f"{d}.json").read_text(encoding="utf-8")))
                for d in ["brisa_sonics", "corvane_audio", "hollin_pro"])
    return {"name": name, "table0": acc0["table"], "table1": acc1["table"], "pages_same": same, "pages": pages}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("configs", nargs="+")
    ap.add_argument("--rep", type=int, default=1)
    ap.add_argument("--graphs", default="")
    a = ap.parse_args()
    res = {"rep": a.rep, "configs": [compare(n, a.rep) for n in a.configs]}
    f = lambda x: f"{100 * x:.1f}"
    md = [f"# 반복 측정 비교 (rep 0 vs rep {a.rep})", "",
          "| 구성 | 유형 | 문항 | 정답률 rep0 | 정답률 rep1 | 차이(%p) | 치명 rep0 | 치명 rep1 | 응답 바뀜 | 라벨 바뀜 | 정답→오답 | 오답→정답 |",
          "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for c in res["configs"]:
        for t, v in c["by_type"].items():
            md.append(f"| {c['name']} | {t} | {v['n']} | {f(v['acc0'])} | {f(v['acc1'])} | "
                      f"{100 * (v['acc1'] - v['acc0']):+.1f} | {v['fatal0']} | {v['fatal1']} | {v['raw_changed']} | "
                      f"{v['label_changed']} | {v['flip_to_wrong']} | {v['flip_to_right']} |")
    md += ["", "치명이 한쪽에서만 나온 문항:", ""]
    for c in res["configs"]:
        v = c["by_type"]["ALL"]
        md.append(f"- {c['name']}: rep0에만 {v['fatal_only0'] or '없음'}, rep{a.rep}에만 {v['fatal_only1'] or '없음'}")
    if a.graphs:
        g = res["graphs"] = graphs(a.graphs, a.rep)
        md += ["", f"## 그래프 추출 ({a.graphs}): 그림 쪽 {g['pages']}개 중 추출 결과가 똑같은 쪽 {g['pages_same']}개", "",
               "| 양식 | 간선 재현율 rep0 | rep1 | 간선 정밀도 rep0 | rep1 | 탭 위치 rep0 | rep1 | 본선 일치 rep0 | rep1 |",
               "|---|---|---|---|---|---|---|---|---|"]
        for k in g["table0"]:
            x, y = g["table0"][k], g["table1"][k]
            md.append(f"| {k} | {f(x['recall'])} | {f(y['recall'])} | {f(x['precision'])} | {f(y['precision'])} | "
                      f"{f(x['tap_acc'])} | {f(y['tap_acc'])} | {x['chain_exact']} | {y['chain_exact']} |")
    out = ROOT / "runs" / "W7"
    out.mkdir(parents=True, exist_ok=True)
    (out / "rep_compare.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    (out / "rep_compare.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    sys.stdout.reconfigure(encoding="utf-8")
    print("\n".join(md))


if __name__ == "__main__":
    main()
