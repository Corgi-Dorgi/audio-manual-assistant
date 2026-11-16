"""구성별 answers.jsonl을 모아 비교표·위험도 표·오답 원인 분류표·효과 분해표를 만든다 (4주차 report_w4.py에서 이름 바꿈).

사용:  python scripts/report_compare.py c1_none c2_text c2c_text --out W5   → runs/W5/compare.md, compare.json
  - 구성의 결과는 runs/<구성 파일의 run_dir, 기본 W4_baseline>/<구성>/ 에서 읽는다.
  - 효과 분해 (2026-11-16 결정): ① → ② 검색 효과, ② → ②c 판정 방식 효과(LLM 판정 → 코드 판정),
    ②c → ③c·④c·⑤ 그림을 읽은 효과. 비교하는 두 구성이 모두 있을 때만 그 줄을 낸다.
모델 호출 없음 (저장된 채점 결과만 읽는다). 채점 규칙을 바꿨으면 run_baseline.py를 다시 돌리면 캐시로 재채점된다.
"""
import argparse
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from evalrag.evaluate.causes import CAUSES  # noqa: E402

RUNS = ROOT / "runs"
LABELS = ["가능", "경계", "불가", "판정 불가"]
RIGHT = ("정답", "근거 오류")
STEPS = [("c1_none", "c2_text", "검색 효과 (① → ②)"),
         ("c2_text", "c2c_text", "판정 방식 효과 (② → ②c)"),
         ("c2c_text", "c3c_caption", "그림 효과: 캡션 (②c → ③c)"),
         ("c3c_caption", "c3c_caption_crop", "입력 방식: 쪽 전체 → 그림 확대 (③c)"),
         ("c2c_text", "c4c_image", "그림 효과: 이미지 (②c → ④c)"),
         ("c2c_text", "c5_graph", "그림 효과: 그래프 추출 (②c → ⑤)"),
         ("c2c_text", "c4c_image_crop", "그림 효과: 이미지·확대 (②c → ④c b)"),
         ("c2c_text", "c5_graph_crop", "그림 효과: 그래프·확대 (②c → ⑤ b)"),
         ("c4c_image", "c4c_image_crop", "입력 방식: 쪽 전체 → 그림 확대 (④c)"),
         ("c5_graph", "c5_graph_crop", "입력 방식: 쪽 전체 → 그림 확대 (⑤)")]


def pct(x):
    return "–" if x is None else f"{100 * x:.1f}"


def signed(x):
    return "–" if x is None else f"{100 * x:+.1f}"


def run_dir(name):
    cfg = json.loads((ROOT / "configs" / f"{name}.json").read_text(encoding="utf-8"))
    return RUNS / cfg.get("run_dir", "W4_baseline") / name


def main(names, out):
    runs = {n: [json.loads(line) for line in open(run_dir(n) / "answers.jsonl", encoding="utf-8")] for n in names}
    summ = {n: json.loads((run_dir(n) / "summary.json").read_text(encoding="utf-8")) for n in names}
    md, js = [], {n: {} for n in names}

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
        js[n]["confusion"] = {f"{g}|{p}": c for (g, p), c in m.items()}

    md += ["## 3. 오답 원인 분류", "",
           "원인은 앞에서부터 처음 맞는 하나 (`src/evalrag/evaluate/causes.py`): 형식 → 발췌 없음(①) → 검색 실패 → 그림 필요 → 지어냄 → 읽기 실패 → 판단 실패. "
           "코드 판정 구성에는 판단 실패가 없다(값이 다 맞는데 틀리면 참·거짓 항목을 잘못 읽은 것 → 읽기 실패).", ""]
    for n in names:
        md += [f"**{n}**", "", "| 유형 | 오답 | " + " | ".join(CAUSES) + " |", "|---" * (len(CAUSES) + 2) + "|"]
        for t in ["ALL", "T", "F", "TF"]:
            rs = [r for r in runs[n] if t == "ALL" or r["qtype"] == t]
            c = Counter(r["cause"] for r in rs if r["cause"])
            md.append(f"| {t} | {sum(c.values())} | " + " | ".join(str(c[k]) for k in CAUSES) + " |")
            js[n][f"causes_{t}"] = dict(c)
        fat = Counter(r["cause"] for r in runs[n] if r["cat"].startswith("치명"))
        md += ["", f"치명 {sum(fat.values())}건의 원인: " + (", ".join(f"{k} {v}" for k, v in fat.most_common()) or "없음"), ""]
        js[n]["fatal_causes"] = dict(fat)

    md += ["## 4. 문항 틀별 정답률 (점검표 5: 문장 양식이 하나라 틀별 차이를 본다)", "",
           "| 틀 | 문항 | " + " | ".join(names) + " |", "|---" * (len(names) + 2) + "|"]
    for f in sorted({r["family"] for r in runs[names[0]]}):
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
    qs = {json.loads(line)["qid"]: json.loads(line)
          for line in open(ROOT / "data" / "questions" / "dev.jsonl", encoding="utf-8")}
    for n in names:
        rs = [r for r in runs[n] if r["qtype"] == "TF" and qs[r["qid"]]["meta"].get("decided_by") == "figure"
              and r["gold"] == "불가"]
        md.append(f"| {n} | {len(rs)} | {sum(r['cat'] in RIGHT for r in rs)} | {sum(r['cat'].startswith('치명') for r in rs)} | "
                  f"{sum(r['cat'] == '회피' for r in rs)} |")
    md.append("")

    md += effects(names, summ, js) + device_metric(names, runs, js)
    base = RUNS / out
    base.mkdir(parents=True, exist_ok=True)
    (base / "compare.md").write_text("\n".join(md), encoding="utf-8")
    (base / "compare.json").write_text(json.dumps(js, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n".join(md))


def effects(names, summ, js):
    md = ["## 7. 효과 분해 (정답률·회피율·여부형 정답률은 %p 차이, 치명은 건수 차이)", "",
          "두 구성은 한 가지만 다르다. 판정 방식 효과는 같은 검색·같은 발췌에서 라벨을 모델이 내는지 코드가 내는지의 차이, "
          "그림 효과는 같은 코드 판정에서 그림을 읽는지의 차이다.", "",
          "| 비교 | 유형 | 정답률 | 치명 | 회피율 | 여부형 정답률 |", "|---|---|---|---|---|---|"]
    js["effects"] = {}
    for a, b, title in STEPS:
        if a not in names or b not in names:
            continue
        for t in ["ALL", "T", "F", "TF"]:
            sa, sb = summ[a]["by_type"][t], summ[b]["by_type"][t]

            def d(k):
                return None if sa[k] is None or sb[k] is None else sb[k] - sa[k]
            md.append(f"| {title} | {t} | {signed(d('accuracy'))} | {sb['fatal'] - sa['fatal']:+d} | "
                      f"{signed(d('avoid_rate'))} | {signed(d('binary_accuracy'))} |")
            js["effects"].setdefault(title, {})[t] = {"accuracy": d("accuracy"), "fatal": sb["fatal"] - sa["fatal"]}
    return md + [""]


def device_metric(names, runs, js):
    """근거 쪽 장비 이름 지표(모든 구성)와 코드 판정에서 버린 항목. ②에서는 지표로만 쓰고 답을 바꾸지 않는다."""
    md = ["## 8. 장비 이름 확인", "",
          "근거 쪽 = 답이 근거로 적은 쪽 중 검색된 쪽. '이름 없는 쪽' = 그 쪽 글자에 질문한 장비 이름이 없음(글자 없는 그림 쪽은 셈에서 뺌). "
          "버린 항목 = 코드 판정 구성에서 질문한 장비와 이름이 달라 코드가 버린 항목. ②에서는 지표로만 쓰고 답을 바꾸지 않았다.", "",
          "| 구성 | 근거 쪽을 적은 답 | 이름 없는 쪽을 근거로 쓴 답 | 그중 오답 | 그중 치명 | 그중 지어냄 | 항목을 버린 답 | 버린 항목 | 버린 답 중 정답 |",
          "|---|---|---|---|---|---|---|---|---|"]
    for n in names:
        rs = [r for r in runs[n] if "ev_device" in r]
        if not rs:
            continue
        cited = [r for r in rs if sum(r["ev_device"][:2])]
        miss = [r for r in cited if r["ev_device"][1]]
        drop = [r for r in rs if r.get("dropped")]
        row = {"cited": len(cited), "no_name": len(miss), "no_name_wrong": sum(r["cat"] not in RIGHT for r in miss),
               "no_name_fatal": sum(r["cat"].startswith("치명") for r in miss),
               "no_name_made_up": sum(r["cause"] == "지어냄" for r in miss),
               "dropped_answers": len(drop), "dropped_items": sum(len(r["dropped"]) for r in drop),
               "dropped_right": sum(r["cat"] in RIGHT for r in drop)}
        js[n]["device_check"] = row
        md.append(f"| {n} | {row['cited']} | {row['no_name']} | {row['no_name_wrong']} | {row['no_name_fatal']} | "
                  f"{row['no_name_made_up']} | {row['dropped_answers']} | {row['dropped_items']} | {row['dropped_right']} |")
    return md + [""]


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("names", nargs="*", default=["c1_none", "c2_text"])
    ap.add_argument("--out", default="W4_baseline")
    a = ap.parse_args()
    main(a.names, a.out)
