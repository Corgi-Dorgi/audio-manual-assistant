"""docs/위험도_정의.md 1절(경계값·조건 결합)과 장비군별 규칙."""
import pytest

from domains.audio.devices import DspSpec, MixerSpec, WirelessSpec, make_maker
from domains.audio.rules import DspReq, MixerReq, WirelessReq, judge
from evalrag.judge import Check, Quantity, combine
from evalrag.labels import Label

P, B, I, U = Label.POSSIBLE, Label.BORDERLINE, Label.IMPOSSIBLE, Label.UNDETERMINED


@pytest.mark.parametrize("r,s,exp,label", [
    (10, 10, None, B),     # r = s → 경계
    (9, 10, None, P),      # 여유 정확히 10% → 가능
    (9.2, 10, None, B),    # 여유 8%
    (11, 10, None, I),     # r > s
    (20, 16, 32, B),       # 확장해야만 됨 → 경계
    (40, 16, 32, I),       # 확장해도 안 됨
    (5, None, None, U),    # 사양 없음
    (27, 30, None, P),     # 여유 10%, 부동소수 경계
])
def test_quantity_boundaries(r, s, exp, label):
    assert Quantity("q", r, s, exp).judge() == label


def test_check_has_no_borderline():
    assert Check("c", True).judge() == P
    assert Check("c", False).judge() == I
    assert Check("c", None).judge() == U


def test_combine_order():
    assert combine([I, U]) == I        # 불가 + 사양 없음 → 불가
    assert combine([B, U]) == U        # 경계 + 사양 없음 → 판정 불가
    assert combine([P, B]) == B
    assert combine([P, P]) == P
    with pytest.raises(ValueError):
        combine([])


MIX = MixerSpec("T-M16X", local_inputs=16, max_inputs=32, aux_buses=8, fx_racks=4, matrices=None)


def test_mixer():
    assert judge(MIX, MixerReq(inputs=12, aux=6))[0] == P          # 입력·AUX 모두 여유 25%
    assert judge(MIX, MixerReq(inputs=12, aux=8))[0] == B          # AUX r = s
    assert judge(MIX, MixerReq(inputs=24))[0] == B                 # 스테이지박스 필요
    assert judge(MIX, MixerReq(inputs=12, aux=9))[0] == I
    assert judge(MIX, MixerReq(inputs=12, matrices=2))[0] == U     # 매트릭스 사양 없음
    assert judge(MIX, MixerReq(aux=9, matrices=2))[0] == I         # 불가가 판정 불가보다 우선


def test_wireless():
    w = WirelessSpec("T-W1B", "B", (518.0, 582.0), {"G1": 12, "G2": 16}, 250.0)
    assert judge(w, WirelessReq(10, "G1", 530.0))[0] == P          # 여유 2/12 = 16.7%
    assert judge(w, WirelessReq(11, "G1", 530.0))[0] == B          # 여유 1/12 = 8.3%
    assert judge(w, WirelessReq(12, "G1", 600.0))[0] == I          # 범위 밖
    assert judge(w, WirelessReq(4, "G9", 530.0))[0] == I           # 없는 그룹


def test_dsp():
    d = DspSpec("T-P48", 4, 8, 341.0, {1: [1, 2], 2: [3]})
    assert judge(d, DspReq(delay_ms=341.0))[0] == B
    assert judge(d, DspReq(delay_ms=300.0, route=(1, 2)))[0] == P
    assert judge(d, DspReq(route=(2, 1)))[0] == I
    assert judge(DspSpec("T", 4, 8, None, None), DspReq(delay_ms=10, route=(1, 1)))[0] == U


def test_maker_generation_is_reproducible():
    assert make_maker("Corvane Audio", 7).to_dict() == make_maker("Corvane Audio", 7).to_dict()
    assert make_maker("Corvane Audio", 7).to_dict() != make_maker("Corvane Audio", 8).to_dict()
