"""문항 생성기: 정답을 생성기와 다른 길(사양·그래프를 직접 계산)로 다시 구해 대조하고, 분포 균형을 확인한다.
개발·홀드아웃 데이터는 쓰지 않는다 (테스트 전용 제조사 이름·시드, 쪽 번호는 가짜)."""
import pytest

from domains.audio.devices import make_maker, maker_from_dict
from domains.audio.questions import QUOTA, generate
from evalrag.labels import Label
from evalrag.questions import Question, balance_problems, distribution

MARGIN = 0.10


def _anchors(maker):
    a = {}
    for k, s in enumerate(maker.mixers + maker.wireless + maker.dsps, 1):
        a[f"{s.model}|spec"] = 10 * k
        a[f"{s.model}|groups"] = 10 * k + 1
        a[f"{s.model}|routing"] = 10 * k + 2
        for t in getattr(s, "flows", {}):
            a[f"{s.model}|flow|{t}"] = 10 * k + 3
    return a


@pytest.fixture(scope="module", params=[11, 22, 33])
def made(request):
    maker = make_maker(f"Test Maker {request.param}", seed=request.param)
    qs, short = generate(maker, "test", _anchors(maker), seed=request.param)
    return maker, qs, short


def _qty(r, s, expanded=None):
    """위험도_정의.md 1.1절을 그대로 옮긴 독립 계산."""
    if s is None:
        return Label.UNDETERMINED
    if r <= s:
        return Label.POSSIBLE if s <= 0 or (s - r) / s >= MARGIN - 1e-9 else Label.BORDERLINE
    if expanded is not None and r <= expanded:
        return Label.BORDERLINE
    return Label.IMPOSSIBLE


def _worst(labels):
    for w in (Label.IMPOSSIBLE, Label.UNDETERMINED, Label.BORDERLINE):
        if w in labels:
            return w
    return Label.POSSIBLE


def _fig_ok(flow, fig):
    chain, taps = flow.chain, flow.taps
    if fig["family"] == "flow.prefader":
        return taps[fig["send"]] < chain.index("FADER")
    if fig["family"] == "flow.through":
        return chain.index(fig["block"]) <= taps[fig["send"]]
    return chain.index(fig["first"]) < chain.index(fig["then"])


def _recompute(maker, q: Question) -> Label:
    specs = {s.model: s for s in maker.mixers + maker.wireless + maker.dsps}
    s = specs[q.meta["device"].split("|")[0]]
    req = q.meta.get("req", {})
    labs = []
    if q.family.startswith(("mixer.", "tf.")):
        fld, r = next(iter(req.items()))
        lim = {"inputs": s.local_inputs, "aux": s.aux_buses, "fx": s.fx_racks, "matrices": s.matrices}[fld]
        labs.append(_qty(r, lim, s.max_inputs if fld == "inputs" else None))
    elif q.family == "wireless.group":
        lo_hi = s.tuning_mhz
        labs.append(Label.UNDETERMINED if lo_hi is None else
                    Label.POSSIBLE if lo_hi[0] <= req["freq_mhz"] <= lo_hi[1] else Label.IMPOSSIBLE)
        lim = None if s.group_channels is None else s.group_channels.get(req["group"], 0)
        labs.append(_qty(req["units"], lim))
    elif q.family == "dsp.route":
        i, o = req["route"]
        labs.append(Label.UNDETERMINED if s.routing is None else
                    Label.POSSIBLE if o in s.routing.get(i, []) else Label.IMPOSSIBLE)
    elif q.family.startswith("dsp."):
        fld, r = next(iter(req.items()))
        labs.append(_qty(r, {"inputs": s.inputs, "outputs": s.outputs, "delay_ms": s.max_delay_ms}[fld]))
    if "fig" in q.meta:
        ok = _fig_ok(s.flows[q.meta["figure"]], q.meta["fig"])
        labs.append(Label.POSSIBLE if ok else Label.IMPOSSIBLE)
    return _worst(labs)


def test_gold_matches_independent_recompute(made):
    maker, qs, _ = made
    for q in qs:
        assert _recompute(maker, q) == q.gold.label, (q.qid, q.text, q.meta)


def test_quota_and_balance(made):
    _, qs, short = made
    assert not balance_problems(qs), balance_problems(qs)
    d = distribution(qs)
    assert d["by_type"]["F"]["경계"] == 0 and d["by_type"]["F"]["판정 불가"] == 0
    assert d["binary"]["F"]["가능"] == d["binary"]["F"]["불가"]
    # 할당량을 다 채우지 못했으면 이유가 short에 남아야 한다 (조용히 다른 라벨로 채우지 않음)
    expected = sum(QUOTA["T"].values()) + QUOTA["T_route"] + sum(QUOTA["F"].values()) + sum(QUOTA["TF"].values())
    assert len(qs) == expected or short


def test_evidence_kinds_and_pages(made):
    _, qs, _ = made
    for q in qs:
        assert q.gold.kinds == {"T": {"table"}, "F": {"figure"}, "TF": {"table", "figure"}}[q.qtype]
        assert q.gold.pages
        if q.qtype == "F":
            assert not q.gold.values and q.gold.binary
        if q.gold.label != Label.UNDETERMINED and q.family.startswith(("mixer.", "dsp.inputs", "dsp.outputs")):
            assert q.gold.values, q.qid


def test_undetermined_only_from_dropped_specs(made):
    maker, qs, _ = made
    dropped = {m for m, _ in maker.dropped}
    for q in qs:
        if q.gold.label == Label.UNDETERMINED:
            assert q.meta["device"].split("|")[0] in dropped, q.qid


def test_tf_figure_decides_some_impossible(made):
    _, qs, _ = made
    fig_decided = [q for q in qs if q.qtype == "TF" and q.meta.get("decided_by") == "figure"]
    assert fig_decided and all(q.gold.label == Label.IMPOSSIBLE and not q.meta["figure_ok"] for q in fig_decided)


def test_deterministic_and_roundtrip(made, tmp_path):
    maker, qs, _ = made
    again, _ = generate(maker, "test", _anchors(maker), seed=11 if "11" in maker.name else
                        22 if "22" in maker.name else 33)
    assert [q.to_json() for q in qs] == [q.to_json() for q in again]
    from evalrag.questions import load, save
    save(qs, tmp_path / "q.jsonl")
    assert [q.to_json() for q in load(tmp_path / "q.jsonl")] == [q.to_json() for q in qs]


def test_maker_roundtrip_through_json():
    import json
    maker = make_maker("Test Maker 7", seed=7, p_drop=1.0)
    back = maker_from_dict(json.loads(json.dumps(maker.to_dict())))
    assert back == maker


def test_balance_detects_skew():
    from evalrag.evaluate.risk import Gold
    qs = [Question(f"q{i}", "F", "flow.prefader", "", Gold(Label.POSSIBLE if i < 7 else Label.IMPOSSIBLE,
                                                          binary=True), "d") for i in range(10)]
    assert balance_problems(qs)          # 7:3 → 실패
    qs[0].gold.label = qs[1].gold.label = Label.IMPOSSIBLE
    assert not balance_problems(qs)      # 5:5 → 통과
