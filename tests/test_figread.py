"""6주차: ⑤ 그래프 → 조건 계산(flow_check), 그래프 출력 파서, 그림 항목 바꿔 넣기. Ollama 없이 돈다."""
import json
from pathlib import Path

from domains.audio.decide import FIG, decide
from domains.audio.figread import flow_check, graph_item, parse_graphs
from evalrag.labels import Label
from evalrag.questions import load

ROOT = Path(__file__).resolve().parents[1]
DEV = load(ROOT / "data" / "questions" / "dev.jsonl")


def _truth_graphs():
    """개발 truth.json의 흐름도를 ⑤ 추출 형식으로 바꾼 '완벽한 추출'. (문서, 쪽) → 그래프 목록."""
    out = {}
    for d in ("brisa_sonics", "corvane_audio", "hollin_pro"):
        t = json.loads((ROOT / "data" / "virtual" / d / "truth.json").read_text(encoding="utf-8"))
        flows = {(m["model"], k): f for m in t["maker"]["mixers"] for k, f in m["flows"].items()}
        for fig in t["figures"]:
            f = flows[(fig["model"], fig["title"])]
            out.setdefault((d, fig["page"]), []).append(
                {"device": fig["model"], "title": fig["title"], "chain": f["chain"],
                 "after": {s: f["chain"][k] for s, k in f["taps"].items()}})
    return out


def test_flow_check_reproduces_every_figure_condition():
    """완벽한 그래프면 F·TF 150문항의 그림 조건이 모두 정답과 같다 (⑤ 판정 코드에 판단 실패가 없다는 근거)."""
    graphs = _truth_graphs()
    qs = [q for q in DEV if "fig" in q.meta]
    assert len(qs) == 150
    for q in qs:
        it, rec = graph_item(q, graphs, sorted(q.gold.pages))
        want = q.meta.get("figure_ok", q.gold.label == Label.POSSIBLE)
        assert it is not None and it.value == want, q.qid


def test_flow_check_missing_parts_are_none():
    fig = {"family": "flow.prefader", "send": "AUX 1"}
    assert flow_check(["INPUT", "EQ", "FADER", "MAIN"], {"AUX 1": "EQ"}, fig) is True
    assert flow_check(["INPUT", "EQ", "FADER", "MAIN"], {"AUX 1": "FADER"}, fig) is False
    assert flow_check(["INPUT", "EQ", "FADER", "MAIN"], {"AUX 2": "EQ"}, fig) is None        # 송출을 못 뽑음
    assert flow_check(["INPUT", "EQ", "FADER", "MAIN"], {"AUX 1": "COMP"}, fig) is None      # 본선에 없는 블록
    assert flow_check(["INPUT", "HPF", "EQ"], {}, {"family": "flow.order", "first": "EQ", "then": "COMP"}) is None


def test_parse_graphs_and_wrong_device_graph_is_ignored():
    g = parse_graphs('{"figures": [{"device": "XX-M1-1", "title": "Mono input channel", "chain": ["INPUT", "EQ"],'
                     ' "sends": [{"name": "AUX 1", "after": "INPUT"}, "bad"]}, {"device": "y"}]}')
    assert len(g) == 1 and g[0]["after"] == {"AUX 1": "INPUT"}
    q = next(q for q in DEV if q.qtype == "F")
    d, p = sorted(q.gold.pages)[0]
    it, _ = graph_item(q, {(d, p): g}, [(d, p)])
    assert it is None                                        # 다른 장비의 그래프는 쓰지 않는다 → 판정 불가
    assert decide(q, []).label == Label.UNDETERMINED
    assert FIG == "figure_condition"
