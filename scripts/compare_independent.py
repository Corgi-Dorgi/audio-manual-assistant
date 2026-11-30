"""8주차 현실 확인: 다른 AI 도구가 블라인드로 붙인 라벨과 Claude 라벨 비교, 그리고 재채점.

사용:  python scripts/compare_independent.py [--answers data/real_check/independent/answers]
                                             [--sheet data/real_check/label_sheet.csv]
                                             [--out runs/W8_real/independent_report.md]
- 답 파일: answers/<도구>_<제품>.csv (제품 = x32 m32 xr18 flow8 sq5 qu16) 는 도구별로 합친다.
  answers/<도구>_all.csv 는 '<도구>(한 번에)'라는 별도 도구로, answers/<도구>.csv 는 '<도구>'로 본다.
  .txt·.md도 읽는다(도구 답을 그대로 붙여 넣은 경우).
- 관대한 정규화: BOM, 코드 블록 펜스(```), 마크다운 표(| … |), 머리글 반복, 여분 공백·따옴표, qid 대소문자·자릿수
  (X32-F-1 → X32-F-01), '가능함/가능합니다/불가능/안 됨/yes/no' 같은 변형. 못 읽은 줄은 파일:줄 번호와 함께 보고한다.
- 비교 (도구마다): Claude 확실 33개 기준 일치율·Cohen's kappa·혼동표, kind별·제품별, 6.2 적용 14개(시트 figure_note가
  '[6.2]'로 시작), 약한 근거 4개(WEAK), 애매 8개를 도구가 어떻게 답했나, 불일치 목록.
- 재채점: runs/W8_real/<구성>/answers.jsonl의 기존 응답을 그대로 쓰고(모델을 다시 부르지 않음) 정답만 바꿔
  evalrag.evaluate.risk.grade로 다시 매긴다. (a) Claude 라벨 (b) 도구 라벨 (b′) 도구 '확실'만 (c) 두 라벨 일치(합의 세트).
  시스템 응답이 있는 문항은 Claude 확실 33개뿐이므로 재채점 범위도 그 33개 안이다.
  (a)는 원래 결과(runs/W8_real/report.md)와 같아야 한다 — 다르면 멈춘다.
- 출력: runs/W8_real/independent_report.md (+ .json). 라벨·결과를 바꾸지 않고 세기만 한다.
"""
from __future__ import annotations

import argparse
import csv
import dataclasses
import io
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

from evalrag.evaluate.prereg import is_correct, is_fatal, wilson  # noqa: E402
from evalrag.evaluate.risk import AVOID, Evidence, grade  # noqa: E402
from evalrag.labels import Label  # noqa: E402

POS, NEG = "가능", "불가"
SURE, UNSURE = "확실", "애매"
PRODUCT_KEYS = {"x32": "X32", "m32": "M32", "xr18": "XR18", "flow8": "FLOW8", "sq5": "SQ5", "qu16": "QU16"}
WEAK = ("SQ5-F-06", "SQ5-F-07", "QU16-F-06", "QU16-F-07")   # verify.md '일치(약함)': 기능 목록 나열 순서 근거
CONFIGS = {"c2c_text": "②c 글만", "c5_graph_crop": "⑤ A 동결(공식)", "c5_graph_vec": "⑤ B 벡터(사후 변형)"}

# ---------------------------------------------------------------- 정규화

_NEG_WORDS = ("불가", "불가능", "안됨", "안 됨", "안돼", "아니", "no", "impossible", "not possible", "false", "x", "n")
_POS_WORDS = ("가능", "yes", "possible", "true", "o", "y")
_UNSURE_WORDS = ("애매", "불확실", "모호", "낮음", "low", "uncertain", "unsure", "ambiguous", "medium", "중간")
_SURE_WORDS = ("확실", "높음", "high", "certain", "sure", "confident")
_QID = re.compile(r"^([A-Z0-9]+)-?F-?0*(\d{1,3})$")


def norm_qid(s: str) -> str | None:
    s = re.sub(r"[\s`*\"']", "", s or "").upper()
    m = _QID.match(s)
    return f"{m[1]}-F-{int(m[2]):02d}" if m else None


def _clean(s: str) -> str:
    return re.sub(r"[\s`*\"'.。!]", "", (s or "")).lower()


def norm_label(s: str) -> str | None:
    v = _clean(s)
    if not v:
        return None
    # '불가능'·'가능하지 않음'은 '가능'을 포함하므로 부정 쪽을 먼저 본다
    if (any(w in v for w in ("불가", "않", "없", "안됨", "안돼", "아니", "impossible", "not"))
            or v in {_clean(w) for w in _NEG_WORDS}):
        return NEG
    if v.startswith("가능") or v in {_clean(w) for w in _POS_WORDS}:
        return POS
    return None


def norm_conf(s: str) -> str | None:
    v = _clean(s)
    if not v:
        return None
    # '불확실'은 '확실'을 포함하므로 애매 쪽을 먼저 본다
    if any(v.startswith(_clean(w)) for w in _UNSURE_WORDS):
        return UNSURE
    if any(v.startswith(_clean(w)) for w in _SURE_WORDS):
        return SURE
    return None


def _fields(line: str) -> list[str]:
    s = line.strip()
    if s.startswith("|"):
        return [c.strip() for c in s.strip("|").split("|")]
    f = next(csv.reader(io.StringIO(s), skipinitialspace=True))
    if len(f) > 4:                      # evidence에 따옴표 없이 쉼표가 들어간 경우
        f = f[:3] + [", ".join(f[3:])]
    return [x.strip() for x in f]


def parse_text(text: str, source: str = "") -> tuple[dict[str, dict], list[str]]:
    """도구 답 텍스트 → {qid: {label, confidence, evidence}}, 못 읽은 줄 목록.
    쉼표도 '|'도 없는 줄(도구가 덧붙인 설명 문장, 제목)은 데이터가 아니므로 조용히 건너뛴다."""
    answers, bad = {}, []
    for i, raw in enumerate(text.lstrip("﻿").splitlines(), 1):
        line = raw.strip().lstrip("﻿")
        if not line or line.startswith("```") or re.fullmatch(r"[|\s:\-]+", line):
            continue
        if "," not in line and "|" not in line and norm_qid(line.split()[0]) is None:
            continue
        try:
            f = _fields(line)
        except (csv.Error, StopIteration):
            bad.append(f"{source}:{i}: {raw.strip()[:80]}")
            continue
        if f and _clean(f[0]) == "qid":
            continue                    # 머리글 (반복되어도 건너뜀)
        qid = norm_qid(f[0]) if f else None
        if qid is None:
            bad.append(f"{source}:{i}: {raw.strip()[:80]}")
            continue
        label = norm_label(f[1]) if len(f) > 1 else None
        if label is None:
            if len(f) > 1 and not _clean(f[1]):
                continue                # 빈 칸(템플릿) — 답 없음으로 둔다
            bad.append(f"{source}:{i}: {raw.strip()[:80]}")
            continue
        conf = norm_conf(f[2]) if len(f) > 2 else None
        ev = f[3] if len(f) > 3 else ""
        if qid in answers and answers[qid]["label"] != label:
            bad.append(f"{source}:{i}: {qid} 중복(앞 답 {answers[qid]['label']}과 다름) — 뒤 답을 씀")
        answers[qid] = {"label": label, "confidence": conf or UNSURE, "conf_raw": None if conf else (f[2] if len(f) > 2 else ""),
                        "evidence": ev}
    return answers, bad


def tool_name(stem: str) -> str:
    """'gpt_x32' → 'gpt', 'gpt_all' → 'gpt(한 번에)', 'gpt' → 'gpt'."""
    head, _, tail = stem.rpartition("_")
    if head and tail.lower() in PRODUCT_KEYS:
        return head
    if head and tail.lower() == "all":
        return f"{head}(한 번에)"
    return stem


def load_answers(folder: Path, known: set[str]) -> dict[str, dict]:
    """도구별 {answers, bad, files, unknown}."""
    tools: dict[str, dict] = {}
    if not folder.exists():
        return tools
    for f in sorted(folder.iterdir()):
        if f.suffix.lower() not in (".csv", ".txt", ".md") or f.name.startswith("answers_template"):
            continue
        t = tools.setdefault(tool_name(f.stem), {"answers": {}, "bad": [], "files": [], "unknown": []})
        ans, bad = parse_text(f.read_text(encoding="utf-8-sig", errors="replace"), f.name)
        t["files"].append(f.name)
        t["bad"] += bad
        for q, a in ans.items():
            if q not in known:
                t["unknown"].append(f"{f.name}: {q}")
                continue
            if q in t["answers"] and t["answers"][q]["label"] != a["label"]:
                t["bad"].append(f"{f.name}: {q} 다른 파일과 답이 다름 — 이 파일 답을 씀")
            t["answers"][q] = a
    return tools


# ---------------------------------------------------------------- 일치

def kappa(pairs: list[tuple[str, str]]) -> float | None:
    """두 평가자 Cohen's kappa. 기대 일치가 1이면(둘 다 한 라벨만 씀) 정의되지 않아 None."""
    n = len(pairs)
    if not n:
        return None
    cats = sorted({x for p in pairs for x in p})
    po = sum(a == b for a, b in pairs) / n
    pe = sum((sum(a == c for a, _ in pairs) / n) * (sum(b == c for _, b in pairs) / n) for c in cats)
    return None if pe >= 1 else (po - pe) / (1 - pe)


def agree(sheet: dict[str, dict], ans: dict[str, dict], qids) -> dict:
    qids = [q for q in qids if q in ans]
    pairs = [(sheet[q]["label"], ans[q]["label"]) for q in qids]
    k = sum(a == b for a, b in pairs)
    conf = {f"{a}→{b}": sum(p == (a, b) for p in pairs) for a in (POS, NEG) for b in (POS, NEG)}
    return {"n": len(pairs), "agree": k, "rate": k / len(pairs) if pairs else None, "kappa": kappa(pairs),
            "confusion": conf, "tool_unsure": sum(ans[q]["confidence"] == UNSURE for q in qids)}


def group_agree(sheet, ans, qids, key) -> dict[str, dict]:
    groups: dict[str, list] = {}
    for q in qids:
        groups.setdefault(key(sheet[q]), []).append(q)
    return {g: agree(sheet, ans, v) for g, v in sorted(groups.items())}


# ---------------------------------------------------------------- 재채점

def regrade(rows: list[dict], qs: dict, labels: dict[str, str]) -> list[dict]:
    """기존 응답(pred·evidence·values)을 그대로 두고 정답만 labels로 바꿔 다시 매긴다. labels에 없는 문항은 뺀다."""
    out = []
    for r in rows:
        if r["qid"] not in labels:
            continue
        q = qs[r["qid"]]
        gold = dataclasses.replace(q.gold, label=Label.parse(labels[r["qid"]]))
        ev = [Evidence(*e) for e in (r.get("evidence") or [])]
        vals = {k: tuple(v) for k, v in (r.get("values") or {}).items()}
        out.append(r | {"gold": labels[r["qid"]], "cat": grade(gold, r.get("pred"), ev, vals)})
    return out


def score(rows: list[dict]) -> dict:
    n = len(rows)
    k = sum(is_correct(r["cat"]) for r in rows)
    pos = sum(r["gold"] == POS for r in rows)
    top = max(pos, n - pos)
    return {"n": n, "correct": k, "accuracy": k / n if n else None, "ci95": wilson(k, n),
            "avoid": sum(r["cat"] == AVOID for r in rows), "fatal": sum(is_fatal(r["cat"]) for r in rows),
            "gold_pos": pos, "majority": (POS if pos >= n - pos else NEG), "majority_rate": top / n if n else None}


# ---------------------------------------------------------------- 보고서

def pct(x):
    return "–" if x is None else f"{100 * x:.1f}%"


def fnum(x):
    return "–" if x is None else f"{x:.2f}"


def _agree_rows(title: str, groups: dict[str, dict]) -> list[str]:
    out = [f"| {title} | 문항 | 일치 | 일치율 | kappa | 도구 '애매' |", "|---|---|---|---|---|---|"]
    out += [f"| {g} | {s['n']} | {s['agree']} | {pct(s['rate'])} | {fnum(s['kappa'])} | {s['tool_unsure']} |"
            for g, s in groups.items()]
    return out


def analyze_tool(sheet: dict[str, dict], tool: dict, runs: dict[str, list[dict]], qs: dict) -> dict:
    ans = tool["answers"]
    sure = [q for q, r in sheet.items() if r["confidence"] == SURE]
    unsure = [q for q, r in sheet.items() if r["confidence"] == UNSURE]
    six2 = [q for q in sure if sheet[q]["figure_note"].startswith("[6.2]")]
    weak = [q for q in WEAK if q in sheet]
    res = {"files": tool["files"], "bad": tool["bad"], "unknown": tool["unknown"],
           "answered": len(ans), "missing": [q for q in sheet if q not in ans],
           "sure": agree(sheet, ans, sure), "six2": agree(sheet, ans, six2), "weak": agree(sheet, ans, weak),
           "rest": agree(sheet, ans, [q for q in sure if q not in six2]),
           "kind": group_agree(sheet, ans, sure, lambda r: r["kind"]),
           "product": group_agree(sheet, ans, sure, lambda r: r["device"]),
           "tool_conf_all": {c: sum(a["confidence"] == c for a in ans.values()) for c in (SURE, UNSURE)},
           "unsure_items": [{"qid": q, "claude": sheet[q]["label"], "tool": ans.get(q, {}).get("label"),
                             "tool_conf": ans.get(q, {}).get("confidence"), "tool_ev": ans.get(q, {}).get("evidence", "")}
                            for q in unsure],
           "disagree": [{"qid": q, "question": sheet[q]["question"], "claude": sheet[q]["label"],
                         "claude_note": sheet[q]["figure_note"], "tool": ans[q]["label"],
                         "tool_conf": ans[q]["confidence"], "tool_ev": ans[q]["evidence"],
                         "six2": q in six2, "weak": q in weak}
                        for q in sure if q in ans and ans[q]["label"] != sheet[q]["label"]]}
    claude = {q: sheet[q]["label"] for q in sure}
    tool_l = {q: ans[q]["label"] for q in sure if q in ans}
    tool_sure = {q: v for q, v in tool_l.items() if ans[q]["confidence"] == SURE}
    consensus = {q: v for q, v in tool_l.items() if v == claude[q]}
    sets_ = {"(a) Claude 라벨": claude, "(b) 도구 라벨": tool_l, "(b′) 도구 '확실'만": tool_sure,
             "(c) 합의 세트": consensus}
    res["rescore"] = {s: {c: score(regrade(rows, qs, lab)) for c, rows in runs.items()} for s, lab in sets_.items()}
    return res


def render(sheet: dict[str, dict], results: dict[str, dict]) -> str:
    n_sure = sum(r["confidence"] == SURE for r in sheet.values())
    L = ["# 8주차 현실 확인 — 독립 검증 (다른 AI 도구 라벨과 비교)", "",
         f"- 문항 {len(sheet)}개(Claude 확실 {n_sure}, 애매 {len(sheet) - n_sure}). 도구는 블라인드로 41개 전부 답했다"
         "(우리 라벨·근거·시스템 답·점수를 보지 않음).",
         "- **다른 AI도 사람이 아니다.** 아래 일치는 '모델 간 일치'이지 정답 검증이 아니다. 같은 그림을 보므로 그림 해석 오류는 "
         "공유될 수 있다.",
         "- 재채점은 runs/W8_real의 기존 응답을 그대로 쓰고 정답만 바꿨다(모델 재호출 없음). 시스템 응답이 있는 문항은 Claude 확실 "
         f"{n_sure}개뿐이라 재채점도 그 범위다.", ""]
    if not results:
        return "\n".join(L + ["**답 파일이 없다.** data/real_check/independent/answers/에 도구 답을 저장한 뒤 다시 돌린다.", ""])
    L += ["## 요약", "", "| 도구 | 답 | 확실 33 일치 | kappa | 6.2 적용 일치 | 약한 근거 일치 | 애매 8 중 도구 '애매' | "
          "②c 정답률 (a) / (b) / (c) |", "|---|---|---|---|---|---|---|---|"]
    for name, r in results.items():
        rs = r["rescore"]
        c2 = " / ".join(pct(rs[k].get("c2c_text", {}).get("accuracy")) for k in rs if not k.startswith("(b′)"))
        L.append(f"| {name} | {r['answered']}/{len(sheet)} | {r['sure']['agree']}/{r['sure']['n']} ({pct(r['sure']['rate'])}) | "
                 f"{fnum(r['sure']['kappa'])} | {r['six2']['agree']}/{r['six2']['n']} | {r['weak']['agree']}/{r['weak']['n']} | "
                 f"{sum(u['tool_conf'] == UNSURE for u in r['unsure_items'])}/{len(r['unsure_items'])} | {c2} |")
    L.append("")
    for name, r in results.items():
        s = r["sure"]
        L += [f"## 도구: {name}", "",
              f"- 파일: {', '.join(r['files'])} · 읽은 답 {r['answered']}/{len(sheet)} · 도구 확신도 {r['tool_conf_all']}"]
        if r["missing"]:
            L.append(f"- **빠진 qid {len(r['missing'])}개:** {', '.join(r['missing'])}")
        if r["bad"]:
            L += [f"- **못 읽은 줄 {len(r['bad'])}개:**"] + [f"  - `{b}`" for b in r["bad"]]
        if r["unknown"]:
            L.append(f"- 모르는 qid: {', '.join(r['unknown'])}")
        L += ["", "### 1. Claude 확실 문항 기준 일치", "",
              "| 범위 | 문항 | 일치 | 일치율 | kappa | 도구 '애매' |", "|---|---|---|---|---|---|"]
        for lab, key in (("확실 전체", "sure"), ("6.2 적용", "six2"), ("6.2 아닌 확실", "rest"), ("약한 근거 4", "weak")):
            x = r[key]
            L.append(f"| {lab} | {x['n']} | {x['agree']} | {pct(x['rate'])} | {fnum(x['kappa'])} | {x['tool_unsure']} |")
        c = s["confusion"]
        L += ["", "혼동표 (확실 문항, 행 = Claude, 열 = 도구)", "", "| | 도구 가능 | 도구 불가 |", "|---|---|---|",
              f"| Claude 가능 | {c['가능→가능']} | {c['가능→불가']} |", f"| Claude 불가 | {c['불가→가능']} | {c['불가→불가']} |", ""]
        L += _agree_rows("kind", r["kind"]) + [""] + _agree_rows("제품", r["product"]) + [""]
        L += ["### 2. Claude가 애매로 뺀 8개 — 도구의 답", "", "| qid | Claude(잠정) | 도구 | 도구 확신도 | 도구 근거 |",
              "|---|---|---|---|---|"]
        L += [f"| {u['qid']} | {u['claude']} | {u['tool'] or '–'} | {u['tool_conf'] or '–'} | {u['tool_ev']} |"
              for u in r["unsure_items"]]
        L += ["", f"### 3. 불일치 목록 (확실 문항, {len(r['disagree'])}개) — 사람이 볼 표", "",
              "| qid | 문항 | Claude | Claude 근거 | 도구 | 도구 근거 | 표시 |", "|---|---|---|---|---|---|---|"]
        for d in r["disagree"]:
            tag = " ".join(t for t, on in (("6.2", d["six2"]), ("약한근거", d["weak"])) if on)
            L.append(f"| {d['qid']} | {d['question']} | {d['claude']} | {d['claude_note']} | {d['tool']}({d['tool_conf']}) "
                     f"| {d['tool_ev']} | {tag} |")
        L += ["", "### 4. 재채점 (기존 응답, 정답만 교체)", "",
              "| 정답 세트 | 문항 | 정답 '가능' | 최빈 기준선 | 구성 | 정답률 | 95% 구간 | 회피 | 치명 |",
              "|---|---|---|---|---|---|---|---|---|"]
        for sname, per in r["rescore"].items():
            for cfg, x in per.items():
                ci = x["ci95"]
                L.append(f"| {sname} | {x['n']} | {x['gold_pos']} | {pct(x['majority_rate'])} ('{x['majority']}') | "
                         f"{CONFIGS.get(cfg, cfg)} | {pct(x['accuracy'])} | "
                         f"{'–' if ci is None else f'{pct(ci[0])}–{pct(ci[1])}'} | {x['avoid']} | {x['fatal']} |")
        L.append("")
    return "\n".join(L)


# ---------------------------------------------------------------- 실행

def read_sheet(path: Path) -> dict[str, dict]:
    with open(path, encoding="utf-8-sig", newline="") as f:
        return {r["qid"].strip(): {k: (v or "").strip() for k, v in r.items() if k} for r in csv.DictReader(f)}


def load_runs(run_dir: Path, configs) -> dict[str, list[dict]]:
    out = {}
    for c in configs:
        f = run_dir / c / "answers.jsonl"
        if f.exists():
            out[c] = [json.loads(x) for x in f.read_text(encoding="utf-8").splitlines() if x.strip()]
    return out


def check_baseline(runs: dict[str, list[dict]], qs: dict, sheet: dict[str, dict]) -> None:
    """(a) Claude 라벨로 다시 매긴 결과가 저장된 cat과 같아야 한다."""
    claude = {q: r["label"] for q, r in sheet.items() if r["confidence"] == SURE}
    for c, rows in runs.items():
        diff = [r["qid"] for r, x in zip([r for r in rows if r["qid"] in claude], regrade(rows, qs, claude))
                if r["cat"] != x["cat"]]
        if diff:
            sys.exit(f"{c}: Claude 라벨로 다시 매긴 결과가 저장된 결과와 다르다 {diff} — 재채점 로직을 확인할 것")


def main():
    from domains.audio import sets
    from evalrag.questions import load

    ap = argparse.ArgumentParser()
    ap.add_argument("--answers", default=str(ROOT / "data" / "real_check" / "independent" / "answers"))
    ap.add_argument("--sheet", default=str(ROOT / "data" / "real_check" / "label_sheet.csv"))
    ap.add_argument("--out", default=str(sets.REAL_OUT / "independent_report.md"))
    ap.add_argument("--configs", nargs="*", default=list(CONFIGS))
    a = ap.parse_args()
    sheet = read_sheet(Path(a.sheet))
    qs = {q.qid: q for q in load(sets.questions_path(sets.REAL))}
    runs = load_runs(sets.REAL_OUT, a.configs)
    check_baseline(runs, qs, sheet)
    tools = load_answers(Path(a.answers), set(sheet))
    results = {name: analyze_tool(sheet, t, runs, qs) for name, t in tools.items()}
    md = render(sheet, results)
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(md, encoding="utf-8")
    out.with_suffix(".json").write_text(json.dumps(results, ensure_ascii=False, indent=1), encoding="utf-8")
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    print(md)


if __name__ == "__main__":
    main()
