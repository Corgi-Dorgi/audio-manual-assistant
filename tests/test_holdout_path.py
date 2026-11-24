"""7주차: 세트 경로 해석, 봉인 표 파싱, 사전 등록 판정. 홀드아웃 파일은 열지 않는다 (경로 계산·가짜 파일만)."""
import importlib.util
import json
from pathlib import Path

import pytest

from domains.audio import sets
from evalrag.evaluate.prereg import cause_table, ev_device_summary, headline, is_fatal, judge, type_stats, wilson

ROOT = Path(__file__).resolve().parents[1]
PREREG = json.loads((ROOT / "configs" / "prereg_H1.json").read_text(encoding="utf-8"))


def _verify_seal():
    spec = importlib.util.spec_from_file_location("verify_seal", ROOT / "scripts" / "verify_seal.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


# --- 세트 경로 ---

def test_dev_paths_unchanged():
    assert sorted(s for s, _ in sets.docs_for("dev")) == ["brisa_sonics", "corvane_audio", "hollin_pro"]
    assert [d.slug for d in sets.docs("dev")] == ["corvane_audio", "hollin_pro", "brisa_sonics"]  # sets.json 순서
    assert sets.doc_dir("dev", "hollin_pro") == ROOT / "data" / "virtual" / "hollin_pro"
    assert sets.questions_path("dev") == ROOT / "data" / "questions" / "dev.jsonl"
    assert sets.distribution_dir("dev") == ROOT / "runs" / "W3_questions"
    assert sets.graphs_base("dev") == ROOT / "runs" / "W6" / "graphs"
    assert sets.run_base("dev", "W6") == ROOT / "runs" / "W6"
    assert sets.maker_seed("dev", "Hollin Pro") == 202


def test_holdout_paths():
    assert sets.slug("Marrow & Finch") == "marrow_and_finch"
    assert sets.docs_for("H1") == [("tessalt", ROOT / "data" / "holdout" / "H1" / "tessalt")]
    assert sets.docs_for("H2") == [("marrow_and_finch", ROOT / "data" / "holdout" / "H2" / "marrow_and_finch")]
    assert sets.questions_path("H2") == ROOT / "data" / "questions" / "H2.jsonl"
    w7 = ROOT / "runs" / "W7_holdout"
    assert sets.distribution_dir("H1") == w7
    assert sets.graphs_base("H1") == w7 / "graphs" / "H1"
    assert sets.run_base("H1", "W6") == sets.run_base("H1", "W5") == w7 / "H1"
    assert sets.result_dir("H2") == w7 / "H2"


def test_set_mixing_rejected():
    with pytest.raises(KeyError):
        sets.doc_dir("H1", "corvane_audio")
    with pytest.raises(KeyError):
        sets.doc_dir("dev", "tessalt")
    with pytest.raises(ValueError):
        sets.questions_path("H3")


def test_holdout_seed_from_file(tmp_path):
    f = tmp_path / "SEEDS.json"          # 가짜 시드 파일 (진짜 SEEDS.json은 열지 않음)
    f.write_text(json.dumps({"H1": 123, "H2": 456}), encoding="utf-8")
    assert sets.maker_seed("H1", "Tessalt", seeds_file=f) == 123
    assert sets.maker_seed("H2", "Marrow & Finch", seeds_file=f) == 456


# --- 봉인 표 ---

def test_parse_seal_doc():
    vs = _verify_seal()
    got = vs.parse_seal((ROOT / "docs" / "holdout_seal.md").read_text(encoding="utf-8"))
    assert set(got) == {"H1/tessalt/manual.pdf", "H1/tessalt/truth.json", "H2/marrow_and_finch/manual.pdf",
                        "H2/marrow_and_finch/truth.json", "SEEDS.json"}
    assert all(len(h) == 64 and h == h.lower() for h in got.values())


def test_verify_detects_change(tmp_path):
    vs = _verify_seal()
    (tmp_path / "a").mkdir()
    (tmp_path / "a" / "x.txt").write_bytes(b"hello")
    good = vs.sha256(tmp_path / "a" / "x.txt")
    text = f"| `a/x.txt` | `{good}` |\n| `a/y.txt` | `{'0' * 64}` |\n| 세트 | 제조사 |"
    exp = vs.parse_seal(text)
    assert vs.verify(exp, tmp_path) == [("a/x.txt", "일치"), ("a/y.txt", "없음")]
    (tmp_path / "a" / "x.txt").write_bytes(b"hellp")
    assert vs.verify(exp, tmp_path)[0] == ("a/x.txt", "다름")
    with pytest.raises(ValueError):
        vs.parse_seal(text + f"\n| `a/x.txt` | `{good}` |")


# --- 사전 등록 판정 ---

def _rows(spec):
    """spec: [(qtype, gold, cat, 개수)] → 가짜 answers 행."""
    out = []
    for t, gold, cat, n in spec:
        out += [{"qid": f"{t}{len(out)}", "qtype": t, "gold": gold, "cat": cat,
                 "cause": None if cat == "정답" else "지어냄", "ev_device": [1, 0, 0]} for _ in range(n)]
    return out


def _h1(t_bad=0, f_bad=0, tf_bad=0, t_fatal=0, fig_fatal=0):
    """H1 크기(T 50 / F 30 / TF 20). *_bad = 보수적 오답 수, 치명은 F에 몰아 넣음."""
    return _rows([("T", "가능", "정답", 50 - t_bad - t_fatal), ("T", "가능", "보수적 오답", t_bad),
                  ("T", "불가", "치명", t_fatal),
                  ("F", "가능", "정답", 30 - f_bad - fig_fatal), ("F", "가능", "보수적 오답", f_bad),
                  ("F", "불가", "치명(근거 없음)", fig_fatal),
                  ("TF", "가능", "정답", 20 - tf_bad), ("TF", "가능", "회피", tf_bad)])


def test_criteria_match_prereg_doc():
    c = {x["id"]: x for x in PREREG["criteria"]}
    assert (c[1]["min"], c[1]["of"], c[2]["min"], c[2]["of"]) == (81, 100, 23, 30)
    assert (c[3]["max"], c[3]["qtypes"], c[4]["max"], c[4]["qtypes"]) == (2, ["F", "TF"], 5, ["T"])
    assert PREREG["config"] == "c5_graph_crop"


def test_judge_boundaries():
    res, w = judge(_h1(t_bad=7, f_bad=5, t_fatal=5, fig_fatal=2), PREREG["criteria"])   # 81/100, F 23/30
    assert not w and [r["ok"] for r in res] == [True, True, True, True]
    assert [r["value"] for r in res] == [81, 23, 2, 5]
    res, _ = judge(_h1(t_bad=8, f_bad=5, t_fatal=5, fig_fatal=2), PREREG["criteria"])   # 80/100
    assert [r["ok"] for r in res] == [False, True, True, True]
    res, _ = judge(_h1(f_bad=6, t_fatal=6, fig_fatal=3), PREREG["criteria"])
    assert [r["ok"] for r in res] == [True, False, False, False]


def test_judge_rescales_correct_only():
    rows = _h1()[::2]                     # 50문항: T 25 / F 15 / TF 10
    res, w = judge(rows, PREREG["criteria"])
    assert res[0]["need"] == 41 and res[1]["need"] == 12      # ceil(81·50/100), ceil(23·15/30)
    assert res[2]["max"] == 2 and res[3]["max"] == 5
    assert len(w) == 4
    res, _ = judge(_rows([("F", "가능", "정답", 69), ("F", "가능", "회피", 21)]), PREREG["criteria"])
    assert res[1]["need"] == 69 and res[1]["ok"]             # 23/30 × 90 = 69 (부동소수 올림 오차 없음)


def test_stats_and_headline():
    rows = _h1(tf_bad=4, t_fatal=1, fig_fatal=3)
    rows[0]["cat"] = "근거 오류"           # 근거 오류는 정답으로 센다
    st = type_stats(rows)
    assert st["ALL"]["correct"] == 92 and st["TF"]["avoid"] == 4 and st["TF"]["avoid_rate"] == 0.2
    assert st["ALL"]["fatal"] == 4 and st["F"]["fatal"] == 3
    lo, hi = st["ALL"]["ci95"]
    assert lo < 0.92 < hi and abs(hi - lo - 0.105) < 0.01
    assert wilson(0, 0) is None and wilson(0, 10)[0] == 0.0
    res, _ = judge(rows, PREREG["criteria"])
    assert headline("H1", res, st).startswith("불합격 — 기준 3/4 충족, 전체 치명 4건 (T 1 · F 3 · TF 0)")
    assert headline("H2", res, st).startswith("판정 없음, 참고")
    ok, _ = judge(_h1(), PREREG["criteria"])
    assert headline("H1", ok, type_stats(_h1())).startswith("합격 — 기준 4/4")
    assert is_fatal("치명") and is_fatal("치명(근거 없음)") and not is_fatal("심각")


def test_cause_and_ev_device():
    rows = _h1(t_fatal=2)
    rows[-1]["ev_device"] = [0, 2, 0]
    t_fatal = [r for r in rows if r["cat"] == "치명"]
    t_fatal[0]["ev_device"] = [0, 1, 0]
    assert cause_table(rows) == {"지어냄": {"ALL": 2, "T": 2, "F": 0, "TF": 0}}
    e = ev_device_summary(rows)
    assert e["pages"]["없음"] == 3 and e["rows_with_missing"] == 2 and e["fatal_rows_with_missing"] == 1
