"""7주차: 세트 실행 결과를 사전 등록 합격선(docs/prereg_H1.md 3절, 값은 configs/prereg_H1.json)으로 판정한다.

사용:  python scripts/judge_prereg.py H1|H2|dev [--config c5_graph_crop]
  - 입력: run_baseline.py --set <세트> 가 남긴 <실행 폴더>/<구성>/answers.jsonl, summary.json
  - H1: 합격/불합격. H2: '판정 없음, 참고'(prereg 5절). dev: 개발 결과로 판정기를 점검할 때만 (공식 판정 아님)
  - 결과: runs/W7_holdout/<세트>/prereg_result.md · .json (기본 구성이 아니면 prereg_result_<구성>.*)
    첫 줄 = 합격 여부 + 전체 치명 건수(수정 ㄴ). 기준별 표, 유형별 정답률·회피율·95% 구간, 원인 분류,
    근거 쪽 장비 이름 지표, 흐름도 그래프 추출 정확도(있으면)
  - 모델을 부르지 않는다. 결과 파일만 읽는다.
"""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

from domains.audio import sets  # noqa: E402
from evalrag.evaluate.prereg import (TYPES, cause_table, ev_device_summary, headline, judge,  # noqa: E402
                                     type_stats)

PREREG = ROOT / "configs" / "prereg_H1.json"


def pct(x):
    return "–" if x is None else f"{100 * x:.1f}%"


def load_run(s: str, config: str):
    cfg = json.loads((ROOT / "configs" / f"{config}.json").read_text(encoding="utf-8"))
    d = sets.run_base(s, cfg.get("run_dir", "W4_baseline")) / config
    rows = [json.loads(x) for x in (d / "answers.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()]
    summ = json.loads((d / "summary.json").read_text(encoding="utf-8"))
    return cfg, d, rows, summ


def graph_accuracy(s: str, cfg: dict):
    fig = cfg.get("figure") or {}
    if fig.get("mode") != "graph":
        return None
    f = sets.graphs_base(s) / fig["graphs"] / "accuracy.json"
    return json.loads(f.read_text(encoding="utf-8"))["table"] if f.exists() else None


def to_markdown(r: dict) -> str:
    L = [f"**{r['headline']}**", "",
         f"- 세트 {r['set']}, 구성 `{r['config']}`, 문항 {r['n']}개, 결과 폴더 `{r['run_dir']}`",
         f"- 합격선: `{r['prereg']}` (docs/prereg_H1.md 3절)"]
    if r["warnings"]:
        L += ["", "**경고**", ""] + [f"- {w}" for w in r["warnings"]]
    L += ["", "## 기준별 판정", "", "| # | 기준 | 문항 | 결과 | 합격선 | 충족 |", "|---|---|---|---|---|---|"]
    for c in r["criteria"]:
        line = f"{c['need']}개 이상" if c["kind"] == "correct" else f"{c['max']}건 이하"
        unit = "개" if c["kind"] == "correct" else "건"
        L.append(f"| {c['id']} | {c['name']} | {c['n']} | {c['value']}{unit} | {line} | {'예' if c['ok'] else '아니오'} |")
    L += ["", "## 유형별 정답률", "",
          "| 유형 | 문항 | 정답 | 정답률 | 95% 구간(Wilson) | 회피율 | 치명 | 최빈 라벨 기준선 | 여부형 정답률 / 우연 |",
          "|---|---|---|---|---|---|---|---|---|"]
    for t in TYPES:
        x = r["by_type"][t]
        ci = "–" if x["ci95"] is None else f"{pct(x['ci95'][0])} ~ {pct(x['ci95'][1])}"
        b = "–" if x.get("binary_chance") is None else f"{pct(x['binary_accuracy'])} / {pct(x['binary_chance'])}"
        L.append(f"| {t} | {x['n']} | {x['correct']} | {pct(x['accuracy'])} | {ci} | {pct(x['avoid_rate'])} | "
                 f"{x['fatal']} | {pct(x['majority_baseline'])} ({x['majority_label']}) | {b} |")
    L += ["", "## 원인 분류 (오답)", "", "| 원인 | 전체 | T | F | TF |", "|---|---|---|---|---|"]
    for c, v in r["causes"].items():
        L.append(f"| {c} | {v['ALL']} | {v['T']} | {v['F']} | {v['TF']} |")
    e = r["ev_device"]
    L += ["", "## 근거 쪽 장비 이름 지표 (지표로만, 판정에 쓰지 않음)", "",
          f"- 근거 쪽: 이름 있음 {e['pages']['있음']}, 없음 {e['pages']['없음']}, 글자 없는 쪽 {e['pages']['글자 없음']}",
          f"- 이름 없는 쪽을 근거로 든 문항 {e['rows_with_missing']}개, 그중 치명 {e['fatal_rows_with_missing']}건"
          f" (전체 치명 {e['fatal_rows']}건)"]
    if r["graph_accuracy"]:
        L += ["", "## 흐름도 그래프 추출 정확도", "",
              "| 양식 | 그림 | 찾음 | 본선 완전 일치 | 간선 재현율 | 간선 정밀도 | 탭 위치 |", "|---|---|---|---|---|---|---|"]
        for k, v in r["graph_accuracy"].items():
            L.append(f"| {k} | {v['figures']} | {v['found']} | {v['chain_exact']} | {pct(v['recall'])} | "
                     f"{pct(v['precision'])} | {pct(v['tap_acc'])} |")
    return "\n".join(L) + "\n"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("set", choices=sets.SETS)
    ap.add_argument("--config", default=None)
    a = ap.parse_args()
    pre = json.loads(PREREG.read_text(encoding="utf-8"))
    config = a.config or pre["config"]
    cfg, run_dir, rows, summ = load_run(a.set, config)
    warns = []
    if summ.get("n") != len(rows):
        warns.append(f"summary.json 문항 수 {summ.get('n')} ≠ answers.jsonl {len(rows)}")
    if len({r["qid"] for r in rows}) != len(rows):
        warns.append("answers.jsonl에 같은 문항이 두 번 있다")
    if summ.get("rep"):
        warns.append(f"반복 측정 결과(rep {summ['rep']})다. 공식 결과는 rep 0")
    if config != pre["config"]:
        warns.append(f"등록된 대상 구성은 {pre['config']}다. {config}는 비교용(합격 판정에 쓰지 않음)")
    res, w = judge(rows, pre["criteria"])
    warns += w
    stats = type_stats(rows)
    for t in TYPES:
        st, sm = stats[t], summ["by_type"].get(t, {})
        st |= {k: sm.get(k) for k in ("binary_n", "binary_accuracy", "binary_chance")}
        if sm and abs(sm["accuracy"] * sm["n"] - st["correct"]) > 1e-6:
            warns.append(f"{t} 정답 수가 summary.json과 다르다 ({sm['accuracy'] * sm['n']:.0f} vs {st['correct']})")
        if sm and sm["fatal"] != st["fatal"]:
            warns.append(f"{t} 치명 수가 summary.json과 다르다 ({sm['fatal']} vs {st['fatal']})")
        exp = pre["expected_n"].get(t)
        if exp is not None and st["n"] != exp:
            warns.append(f"{t} 문항 수 {st['n']}개 (등록 때 가정 {exp}개)")
    head = headline(a.set, res, stats)
    if a.set == "H1" and config != pre["config"]:
        head = "판정 없음(비교용 구성) — " + head.split(" — ", 1)[1]
    out = {"headline": head, "set": a.set, "config": config, "n": len(rows),
           "run_dir": str(run_dir.relative_to(ROOT)).replace("\\", "/"), "prereg": "configs/prereg_H1.json",
           "warnings": warns, "criteria": res, "by_type": stats, "causes": cause_table(rows),
           "ev_device": ev_device_summary(rows), "graph_accuracy": graph_accuracy(a.set, cfg)}
    od = sets.result_dir(a.set)
    od.mkdir(parents=True, exist_ok=True)
    stem = "prereg_result" + ("" if config == pre["config"] else f"_{config}")
    (od / f"{stem}.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    md = to_markdown(out)
    (od / f"{stem}.md").write_text(md, encoding="utf-8")
    print(md)
    for x in warns:
        print("경고:", x, file=sys.stderr)


if __name__ == "__main__":
    main()
