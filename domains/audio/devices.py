"""가상 장비 사양과 생성기. 값 범위는 실제 장비군의 흔한 범위를 본떴고, 특정 제품 값을 베끼지 않는다.

사양 필드가 None이면 '매뉴얼에 그 사양이 없음'을 뜻한다 (판정 불가 문항용).
"""
from __future__ import annotations

import random
from dataclasses import asdict, dataclass, field


@dataclass
class MixerSpec:
    model: str
    local_inputs: int | None          # 본체 입력 채널
    max_inputs: int | None            # 스테이지박스 확장 후 최대 입력 (None = 확장 불가 또는 사양 없음)
    aux_buses: int | None             # 모니터 믹스(AUX) 버스
    fx_racks: int | None
    matrices: int | None


@dataclass
class WirelessSpec:
    model: str
    band: str
    tuning_mhz: tuple[float, float] | None
    group_channels: dict[str, int] | None   # 그룹 → 동시 사용 가능한 호환 채널 수
    min_spacing_khz: float | None


@dataclass
class DspSpec:
    model: str
    inputs: int | None
    outputs: int | None
    max_delay_ms: float | None
    routing: dict[int, list[int]] | None = field(default=None)  # 입력 → 보낼 수 있는 출력 목록


@dataclass
class Maker:
    name: str
    mixers: list[MixerSpec]
    wireless: list[WirelessSpec]
    dsps: list[DspSpec]

    def to_dict(self) -> dict:
        return asdict(self)


# 가상 제조사 이름. 실제 음향 회사와 겹치지 않게 지었다 (생성 전 검색으로 확인할 것).
MAKER_NAMES = ["Corvane Audio", "Hollin Pro", "Brisa Sonics", "Tessalt", "Quillon Systems", "Marrow & Finch"]


def _mixer(rng: random.Random, prefix: str, i: int) -> MixerSpec:
    local = rng.choice([8, 12, 16, 24, 32])
    expand = rng.random() < 0.6
    return MixerSpec(
        model=f"{prefix}-M{local}{'X' if expand else ''}{i}",
        local_inputs=local,
        max_inputs=local + rng.choice([8, 16, 24, 32]) if expand else None,
        aux_buses=rng.choice([4, 6, 8, 10, 12, 16]),
        fx_racks=rng.choice([2, 4, 6, 8]),
        matrices=rng.choice([0, 2, 4, 6, 8]),
    )


_BANDS = [("A", 470.0, 534.0), ("B", 518.0, 582.0), ("C", 606.0, 662.0), ("D", 640.0, 698.0)]


def _wireless(rng: random.Random, prefix: str, i: int) -> WirelessSpec:
    band, lo, hi = rng.choice(_BANDS)
    groups = {f"G{g}": rng.choice([8, 10, 12, 16, 20, 24]) for g in range(1, rng.randint(3, 6))}
    return WirelessSpec(
        model=f"{prefix}-W{i}{band}", band=band, tuning_mhz=(lo, hi),
        group_channels=groups, min_spacing_khz=rng.choice([200.0, 250.0, 300.0, 400.0]),
    )


def _dsp(rng: random.Random, prefix: str, i: int) -> DspSpec:
    ins, outs = rng.choice([(2, 4), (2, 6), (3, 6), (4, 8), (4, 4)])
    full = rng.random() < 0.5
    routing = {k: list(range(1, outs + 1)) if full else sorted(rng.sample(range(1, outs + 1), rng.randint(1, outs)))
               for k in range(1, ins + 1)}
    return DspSpec(
        model=f"{prefix}-P{ins}{outs}{i}", inputs=ins, outputs=outs,
        max_delay_ms=rng.choice([100.0, 200.0, 341.0, 500.0, 650.0, 1000.0]), routing=routing,
    )


def make_maker(name: str, seed: int, n_each: int = 2) -> Maker:
    rng = random.Random(seed)
    prefix = "".join(w[0] for w in name.replace("&", "").split())[:2].upper()
    return Maker(
        name=name,
        mixers=[_mixer(rng, prefix, i) for i in range(1, n_each + 1)],
        wireless=[_wireless(rng, prefix, i) for i in range(1, n_each + 1)],
        dsps=[_dsp(rng, prefix, i) for i in range(1, n_each + 1)],
    )
