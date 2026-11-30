"""8주차 독립 검증: 키트 블라인드, 도구 답 정규화, kappa, 합의 세트 재채점. 가짜 시트·가짜 답만 쓴다(원본·실제 라벨 없음)."""
import csv
import importlib.util
from pathlib import Path

import pytest

from domains.audio.real import COLUMNS, convert

ROOT = Path(__file__).resolve().parents[1]


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


ci = _load("compare_independent")
kit = _load("make_independent_kit")

DOC = "behringer_x32_user-manual"
FIG = "Strip A"


def _row(qid, kind, check, label, conf, note="", **kw):
    r = {c: "" for c in COLUMNS}
    r |= {"qid": qid, "product": "Behringer X32", "device": "X32", "doc": DOC, "page": "70", "figure": FIG,
          "kind": kind, "question": f"X32의 '{FIG}' 흐름도 기준으로, {check} 가능한가?", "label": label,
          "confidence": conf, "figure_note": note} | kw
    return r


ROWS = [
    _row("X32-F-01", "prefader", "Bus 2 송출은 채널 페이더를 내려도 줄지 않아야 한다(페이더 앞 송출).", "가능", "확실",
         "[6.2] 비밀 근거 메모 하나", send="Bus 2"),
    _row("X32-F-02", "through", "Bus 2 송출 신호가 필터(Filt)를 거친 뒤에 나가야 한다.", "불가", "확실",
         "비밀 근거 메모 둘", send="Bus 2", block="Filt"),
    _row("X32-F-03", "order", "채널 신호가 필터(Filt)를 먼저 거치고 그다음 스퀴즈(Sqz)를 거쳐야 한다.", "가능", "확실",
         "비밀 근거 메모 셋", first="Filt", then="Sqz"),
    _row("X32-F-04", "order", "채널 신호가 스퀴즈(Sqz)를 먼저 거치고 그다음 필터(Filt)를 거쳐야 한다.", "불가", "애매",
         "비밀 근거 메모 넷", first="Sqz", then="Filt"),
]


def _sheet_file(tmp_path, rows=ROWS):
    f = tmp_path / "sheet.csv"
    with open(f, "w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=COLUMNS)
        w.writeheader()
        w.writerows(rows)
    return f


# ---------------------------------------------------------------- 키트

def test_kit_is_blind_and_deterministic(tmp_path):
    sheet = _sheet_file(tmp_path)
    texts = kit.build(sheet, tmp_path / "kit")
    again = kit.build(sheet, tmp_path / "kit2")
    assert texts == again                                    # 고정 seed
    blob = "\n".join(texts.values()) + (tmp_path / "kit" / "questions_blind.csv").read_text(encoding="utf-8-sig")
    for r in ROWS:
        assert r["figure_note"] not in blob
    with open(tmp_path / "kit" / "questions_blind.csv", encoding="utf-8-sig") as fh:
        rd = csv.DictReader(fh)
        assert rd.fieldnames == kit.BLIND_COLUMNS
        got = list(rd)
    assert len(got) == 4                                     # 애매 포함 전부
    assert not set(kit.FORBIDDEN_COLUMNS) & set(rd.fieldnames)
    assert all(r["qid"] in texts["prompt_x32.md"] for r in ROWS)
    assert "X32-F-01" not in texts["prompt_m32.md"]
    assert (tmp_path / "kit" / "answers").is_dir()
    tmpl = (tmp_path / "kit" / "answers_template.csv").read_text(encoding="utf-8-sig").splitlines()
    assert tmpl[0] == "qid,label,confidence,evidence" and len(tmpl) == 5


def test_kit_blind_check_catches_leak(tmp_path):
    sheet = _sheet_file(tmp_path)
    with pytest.raises(SystemExit):
        kit.check_blind({"x.md": "…비밀 근거 메모 둘…"}, sheet)


def test_kit_rejects_wrong_page(tmp_path):
    with pytest.raises(SystemExit):
        kit.read_blind(_sheet_file(tmp_path, [ROWS[0] | {"page": "71"}]))


# ---------------------------------------------------------------- 정규화

@pytest.mark.parametrize("s,want", [("가능", "가능"), (" 가능함 ", "가능"), ("가능합니다.", "가능"), ("**가능**", "가능"),
                                    ("Yes", "가능"), ("불가", "불가"), ("불가능", "불가"), ("불가함", "불가"),
                                    ("가능하지 않음", "불가"), ("안 됨", "불가"), ("No", "불가"), ("impossible", "불가"),
                                    ("", None), ("모름", None)])
def test_norm_label(s, want):
    assert ci.norm_label(s) == want


@pytest.mark.parametrize("s,want", [("확실", "확실"), ("확실함", "확실"), ("high", "확실"), ("애매", "애매"),
                                    ("애매함", "애매"), ("불확실", "애매"), ("low", "애매"), ("", None)])
def test_norm_conf(s, want):
    assert ci.norm_conf(s) == want


@pytest.mark.parametrize("s,want", [("X32-F-01", "X32-F-01"), ("x32-f-1", "X32-F-01"), (" `QU16-F-07` ", "QU16-F-07"),
                                    ("FLOW8-F-3", "FLOW8-F-03"), ("hello", None)])
def test_norm_qid(s, want):
    assert ci.norm_qid(s) == want


def test_parse_text_tolerant():
    text = "﻿아래는 답입니다.\n```csv\nqid,label,confidence,evidence\n" \
           "X32-F-01,가능함,확실,\"분기점, 페이더 앞\"\n" \
           "x32-f-2 , 불가능 , 애매 , 쉼표가, 따옴표 없이\n" \
           "qid,label,confidence,evidence\n" \
           "X32-F-03,,,\n" \
           "X32-F-04,글쎄,확실,x\n" \
           "```\n" \
           "| qid | label | confidence | evidence |\n|---|---|---|---|\n| X32-F-05 | 가능 | 모름 | 표 |\n" \
           "설명 끝."
    ans, bad = ci.parse_text(text, "t.csv")
    assert ans["X32-F-01"] == {"label": "가능", "confidence": "확실", "conf_raw": None, "evidence": "분기점, 페이더 앞"}
    assert ans["X32-F-02"]["label"] == "불가" and ans["X32-F-02"]["evidence"] == "쉼표가, 따옴표 없이"
    assert "X32-F-03" not in ans                              # 빈 칸 = 답 없음 (오류 아님)
    assert "X32-F-04" not in ans and any("X32-F-04" in b for b in bad)
    assert ans["X32-F-05"]["confidence"] == "애매" and ans["X32-F-05"]["conf_raw"] == "모름"
    assert len(bad) == 1


def test_tool_name_and_merge(tmp_path):
    assert ci.tool_name("gpt_x32") == "gpt" and ci.tool_name("gpt_all") == "gpt(한 번에)"
    assert ci.tool_name("gemini") == "gemini" and ci.tool_name("my_tool_flow8") == "my_tool"
    (tmp_path / "gpt_x32.csv").write_text("qid,label,confidence,evidence\nX32-F-01,가능,확실,a\n", encoding="utf-8-sig")
    (tmp_path / "gpt_m32.csv").write_text("M32-F-01,불가,애매,b\nZZZ-F-09,가능,확실,c\n", encoding="utf-8")
    (tmp_path / "gpt_all.csv").write_text("X32-F-01,불가,확실,d\n", encoding="utf-8")
    (tmp_path / "answers_template.csv").write_text("X32-F-01,불가,확실,z\n", encoding="utf-8")
    tools = ci.load_answers(tmp_path, {"X32-F-01", "M32-F-01"})
    assert set(tools) == {"gpt", "gpt(한 번에)"}
    assert set(tools["gpt"]["answers"]) == {"X32-F-01", "M32-F-01"}
    assert tools["gpt"]["unknown"] == ["gpt_m32.csv: ZZZ-F-09"]
    assert tools["gpt(한 번에)"]["answers"]["X32-F-01"]["label"] == "불가"


# ---------------------------------------------------------------- kappa

def test_kappa():
    assert ci.kappa([("가능", "가능"), ("불가", "불가")]) == pytest.approx(1.0)
    # po = 0.75, pe = 0.5*0.5 + 0.5*0.5 = 0.5 → 0.5
    pairs = [("가능", "가능"), ("가능", "불가"), ("불가", "불가"), ("불가", "불가")]
    assert ci.kappa(pairs) == pytest.approx((0.75 - 0.5) / 0.5)
    assert ci.kappa([("가능", "가능"), ("가능", "가능")]) is None   # 한 라벨만 → 정의 안 됨
    assert ci.kappa([]) is None


# ---------------------------------------------------------------- 비교·재채점

def _runs():
    # 시스템 응답: 확실 3문항에만 있다 (애매는 세트에서 빠졌으므로)
    base = {"evidence": [[DOC, 70, "figure"]], "values": {}, "context": [[DOC, 70]]}
    return {"c2c_text": [{"qid": "X32-F-01", "pred": "가능", "cat": "정답"} | base,
                         {"qid": "X32-F-02", "pred": "가능", "cat": "치명"} | base,
                         {"qid": "X32-F-03", "pred": "불가", "cat": "보수적 오답"} | base],
            "c5_graph_crop": [{"qid": q, "pred": "판정 불가", "cat": "회피", "evidence": [], "values": {}}
                              for q in ("X32-F-01", "X32-F-02", "X32-F-03")]}


def test_analyze_tool_and_consensus(tmp_path):
    sheet = ci.read_sheet(_sheet_file(tmp_path))
    qs = {q.qid: q for q in convert(ROWS).questions}
    runs = _runs()
    ci.check_baseline(runs, qs, sheet)                       # (a)는 저장된 cat을 그대로 재현해야 한다
    tool = {"files": ["t_x32.csv"], "bad": [], "unknown": [],
            "answers": {"X32-F-01": {"label": "가능", "confidence": "확실", "evidence": "e1"},
                        "X32-F-02": {"label": "가능", "confidence": "애매", "evidence": "e2"},
                        "X32-F-04": {"label": "가능", "confidence": "애매", "evidence": "e4"}}}
    r = ci.analyze_tool(sheet, tool, runs, qs)
    assert r["missing"] == ["X32-F-03"]
    assert r["sure"]["n"] == 2 and r["sure"]["agree"] == 1
    assert r["sure"]["confusion"] == {"가능→가능": 1, "가능→불가": 0, "불가→가능": 1, "불가→불가": 0}
    assert r["six2"]["n"] == 1 and r["six2"]["agree"] == 1
    assert [d["qid"] for d in r["disagree"]] == ["X32-F-02"]
    assert {u["qid"]: u["tool"] for u in r["unsure_items"]} == {"X32-F-04": "가능"}
    rs = r["rescore"]
    a = rs["(a) Claude 라벨"]["c2c_text"]
    assert (a["n"], a["correct"], a["fatal"]) == (3, 1, 1)
    b = rs["(b) 도구 라벨"]["c2c_text"]                       # X32-F-02 정답이 '가능'으로 바뀜 → 치명이 정답으로
    assert (b["n"], b["correct"], b["fatal"]) == (2, 2, 0)
    assert rs["(b′) 도구 '확실'만"]["c2c_text"]["n"] == 1
    c = rs["(c) 합의 세트"]["c2c_text"]                       # 두 라벨이 같은 X32-F-01만
    assert (c["n"], c["correct"], c["gold_pos"], c["majority_rate"]) == (1, 1, 1, 1.0)
    assert rs["(c) 합의 세트"]["c5_graph_crop"]["avoid"] == 1
    md = ci.render(sheet, {"t": r})
    assert "X32-F-02" in md and "모델 간 일치" in md


def test_check_baseline_detects_mismatch(tmp_path):
    sheet = ci.read_sheet(_sheet_file(tmp_path))
    qs = {q.qid: q for q in convert(ROWS).questions}
    runs = _runs()
    runs["c2c_text"][1]["cat"] = "정답"                        # 저장된 결과와 다시 매긴 결과가 어긋남
    with pytest.raises(SystemExit):
        ci.check_baseline(runs, qs, sheet)


def test_render_without_answers(tmp_path):
    sheet = ci.read_sheet(_sheet_file(tmp_path))
    assert "답 파일이 없다" in ci.render(sheet, {})
