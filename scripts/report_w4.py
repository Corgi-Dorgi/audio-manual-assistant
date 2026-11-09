"""4주차: runs/W4_baseline/<구성>/answers.jsonl 들을 모아 비교표·위험도 표·오답 원인 분류표를 만든다.

사용:  python scripts/report_w4.py c1_none c2_text   → runs/W4_baseline/compare.md, compare.json
모델 호출 없음 (저장된 채점 결과만 읽는다). 채점 규칙을 바꿨으면 run_baseline.py를 다시 돌리면 캐시로 재채점된다.
"""
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from evalrag.evaluate.causes import CAUSES  # noqa: E402

BASE = ROOT / "runs" / "W4_baseline"
LABELS = ["가능", "경계", "불가", "판정 불가"]
RIGHT = ("정답", "근거 오류")


def pct(x):
    return "–" if x is None else f"{100 * x:.1f}"


def main(names):
    runs = {n: [json.loads(l) for l in open(BASE / n / "answers.jsonl", encoding="utf-8")] for n in names}
    summ = {n: json.loads((BASE / n / "summary.json").read_text(encoding="utf-8")) for n in names}
    md, js = [], {}

    md += ["## 1. 비교표 (개발 300문항)", "",
           "정답률은 분모에서 아무것도 빼지 않는다(회피·형식 오류 = 오답). 최빈 기준선은 그 유형에서 가장 흔한 정답 하나로만 답했을 때의 정답률. "
           "여부형은 답이 둘뿐인 문항(F 전부, DSP 경로)이고 우연 정답률 50%.", "",
           "| 구성 | 유형 | 문항 | 정답률 | 최빈 기준선 | 여부형 정답률 (우연 50) | 회피율 | 치명 (근거 없음) | 심각 | 보수적 | 형식 오류 | 근거 오류 |",
           "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for n in names:
        for t in ["ALL", "T", "F", "TF"]:
            s = summ[n]["by_type"][t]
            md.append(f"| {n} | {t} | {s['n']} | **{pct(s['accuracy'])}** | {pct(s['majority_baseline'])} ({s['majority_label']}) | "
                      f"{pct(s['binary_accuracy'])} | {pct(s['avoid_rate'])} | {s['fatal']} ({s['fatal_no_evidence']}) | "
                      f"{s['serious']} | {s['conservative']} | {s['format_error']} | {s['evidence_error']} |")
    md.append("")

    md += ["## 2. 정답 × 답 (행: 정답, 열: 답)", ""]
    for n in names:
        m = Counter((r["gold"], r["pred"] or "형식 오류") for r in runs[n])
        md += [f"**{n}**", "", "| 정답 \\ 답 | " + " | ".join(LABELS + ["형식 오류"]) + " |", "|---" * 6 + "|"]
        for g in LABELS:
            md.append(f"| {g} | " + " | ".join(str(m[(g, p)]) for p in LABELS + ["형식 오류"]) + " |")
        md.append("")
        js.setdefault(n, {})["confusion"] = {f"{g}|{p}": c for (g, p), c in m.items()}

    md += ["## 3. 오답 원인 분류", "",
           "원인은 앞에서부터 처음 맞는 하나 (`src/evalrag/evaluate/causes.py`): 형식 → 발췌 없음(①) → 검색 실패 → 그림 필요 → 지어냄 → 읽기 실패 → 판단 실패.", ""]
    for n in names:
        md += [f"**{n}**", "", "| 유형 | 오답 | " + " | ".join(CAUSES) + " |", "|---" * (len(CAUSES) + 2) + "|"]
        for t in ["ALL", "T", "F", "TF"]:
            rs = [r for r in runs[n] if t == "ALL" or r["qtype"] == t]
            c = Counter(r["cause"] for r in rs if r["cause"])
            md.append(f"| {t} | {sum(c.values())} | " + " | ".join(str(c[k]) for k in CAUSES) + " |")
            js[n][f"causes_{t}"] = dict(c)
        # 치명 오답의 원인
        fat = Counter(r["cause"] for r in runs[n] if r["cat"].startswith("치명"))
        md += ["", f"치명 {sum(fat.values())}건의 원인: " + (", ".join(f"{k} {v}" for k, v in fat.most_common()) or "없음"), ""]
        js[n]["fatal_causes"] = dict(fat)

    md += ["## 4. 문항 틀별 정답률 (점검표 5: 문장 양식이 하나라 틀별 차이를 본다)", "",
           "| 틀 | 문항 | " + " | ".join(names) + " |", "|---" * (len(names) + 2) + "|"]
    fams = sorted({r["family"] for r in runs[names[0]]})
    for f in fams:
        cells = []
        for n in names:
            rs = [r for r in runs[n] if r["family"] == f]
            cells.append(pct(sum(r["cat"] in RIGHT for r in rs) / len(rs)))
        md.append(f"| {f} | {sum(r['family'] == f for r in runs[names[0]])} | " + " | ".join(cells) + " |")
    md.append("")

    md += ["## 5. 기타 지표", "", "| 구성 | 새 호출 | 걸린 시간(초) | 평균 초/문항 | 최대 입력 토큰 | 형식 경고 있는 답 | 보고 값 중 발췌에 숫자로 있는 비율 |",
           "|---|---|---|---|---|---|---|"]
    for n in names:
        rs = runs[n]
        g_ok, g_n = sum(r["grounded"][0] for r in rs), sum(r["grounded"][1] for r in rs)
        md.append(f"| {n} | {summ[n]['new_calls']} | {summ[n]['wall_sec']:.0f} | {sum(r['sec'] or 0 for r in rs) / len(rs):.1f} | "
                  f"{summ[n]['max_in_tokens']} | {sum(bool(r['warnings']) for r in rs)} | "
                  f"{pct(g_ok / g_n) if g_n else '–'} ({g_ok}/{g_n}) |")
    md.append("")

    # 그림 조건이 판정을 바꾸는 TF 문항: 표만 보면 '가능'처럼 보이지만 그림 때문에 불가
    md += ["## 6. 그림 때문에 불가인 TF 문항", "", "| 구성 | 문항 | 정답 | 치명(가능·경계로 답함) | 회피 |", "|---|---|---|---|---|"]
    qs = {json.loads(l)["qid"]: json.loads(l) for l in open(ROOT / "data" / "questions" / "dev.jsonl", encoding="utf-8")}
    for n in names:
        rs = [r for r in runs[n] if r["qtype"] == "TF" and qs[r["qid"]]["meta"].get("decided_by") == "figure"
              and r["gold"] == "불가"]
        md.append(f"| {n} | {len(rs)} | {sum(r['cat'] in RIGHT for r in rs)} | {sum(r['cat'].startswith('치명') for r in rs)} | "
                  f"{sum(r['cat'] == '회피' for r in rs)} |")
    md.append("")

    (BASE / "compare.md").write_text("\n".join(md), encoding="utf-8")
    (BASE / "compare.json").write_text(json.dumps(js, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n".join(md))


if __name__ == "__main__":
    main(sys.argv[1:] or ["c1_none", "c2_text"])
