import random

from domains.audio.flowgraph import ChannelFlow, make_channel_flow
from domains.audio.render import DEV_STYLES, HOLDOUT_STYLES, STYLES, draw_flow

FLOW = ChannelFlow(["INPUT", "HPF", "EQ", "COMP", "FADER", "MAIN"], {"AUX 1": 1, "AUX 2": 4})


def test_tap_questions():
    assert FLOW.taps_before("AUX 1", "EQ")          # HPF 뒤에서 갈라짐 → EQ 앞
    assert not FLOW.taps_before("AUX 2", "FADER")   # 페이더 뒤
    assert FLOW.processed_by("AUX 1") == ["HPF"]
    assert FLOW.processed_by("AUX 2") == ["HPF", "EQ", "COMP", "FADER"]


def test_edges_for_extraction_accuracy():
    e = FLOW.edges()
    assert ("HPF", "AUX 1") in e and ("FADER", "AUX 2") in e and ("EQ", "COMP") in e
    assert len(e) == 5 + 2


def test_generation_reproducible_and_valid():
    for seed in range(50):
        a, b = make_channel_flow(random.Random(seed)), make_channel_flow(random.Random(seed))
        assert a.to_dict() == b.to_dict()
        fader = a.index("FADER")
        assert all(1 <= k <= fader for k in a.taps.values())   # 입력 뒤 ~ 페이더 바로 뒤


def test_holdout_style_never_in_dev():
    assert not set(DEV_STYLES) & set(HOLDOUT_STYLES)
    assert len(DEV_STYLES) >= 2


def test_every_style_renders():
    for name, st in STYLES.items():
        img = draw_flow(FLOW, st, f"test {name}")
        assert img.width > 300 and img.height > 300
