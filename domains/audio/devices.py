"""가상 장비 사양과 생성기. 값 범위는 실제 장비군의 흔한 범위를 본떴고, 특정 제품 값을 베끼지 않는다.

사양 필드가 None이면 '매뉴얼에 그 사양이 없음'을 뜻한다 (판정 불가 문항용).
"""
from __future__ import annotations

import random
from dataclasses import asdict, dataclass, field

from domains.audio.flowgraph import ChannelFlow, make_channel_flow


@dataclass
class MixerSpec:
    model: str
    local_inputs: int | None          # 본체 입력 채널
    max_inputs: int | None            # 스테이지박스 확장 후 최대 입력 (None = 확장 불가 또는 사양 없음)
    aux_buses: int | None             # 모니터 믹스(AUX) 버스
    fx_racks: int | None
    matrices: int | None
    flows: dict[str, ChannelFlow] = field(default_factory=dict)  # 그림 제목 → 신호 흐름 그래프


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
    dropped: list[tuple[str, str]] = field(default_factory=list)  # (모델, 필드) — 매뉴얼에서 뺀 사양

    def to_dict(self) -> dict:
        return asdict(self)


# 가상 제조사 이름. 2026-11-09 웹 검색으로 같은 이름의 회사가 없음을 확인했다.
# Quillon Systems는 비슷한 이름(Quillion, 데이터 회사)이 있어 예비로만 둔다.
MAKER_NAMES = ["Corvane Audio", "Hollin Pro", "Brisa Sonics", "Tessalt", "Marrow & Finch", "Quillon Systems"]


def _mixer(rng: random.Random, prefix: str, i: int) -> MixerSpec:
    local = rng.choice([8, 12, 16, 24, 32])
    expand = rng.random() < 0.6
    return MixerSpec(
        model=f"{prefix}-M{local}{'X' if expand else ''}-{i}",
        local_inputs=local,
        max_inputs=local + rng.choice([8, 16, 24, 32]) if expand else None,
        aux_buses=rng.choice([4, 6, 8, 10, 12, 16]),
        fx_racks=rng.choice([2, 4, 6, 8]),
        matrices=rng.choice([0, 2, 4, 6, 8]),
        flows={
            "Mono input channel": make_channel_flow(rng, n_sends=rng.choice([3, 4])),
            "Stereo input channel": make_channel_flow(rng, n_sends=rng.choice([3, 4])),
        },
    )


_BANDS = [("A", 470.0, 534.0), ("B", 518.0, 582.0), ("C", 606.0, 662.0), ("D", 640.0, 698.0)]


def _wireless(rng: random.Random, prefix: str, i: int) -> WirelessSpec:
    band, lo, hi = rng.choice(_BANDS)
    groups = {f"G{g}": rng.choice([8, 10, 12, 16, 20, 24]) for g in range(1, rng.randint(3, 6))}
    return WirelessSpec(
        model=f"{prefix}-W{band}-{i}", band=band, tuning_mhz=(lo, hi),
        group_channels=groups, min_spacing_khz=rng.choice([200.0, 250.0, 300.0, 400.0]),
    )


def _dsp(rng: random.Random, prefix: str, i: int) -> DspSpec:
    ins, outs = rng.choice([(2, 4), (2, 6), (3, 6), (4, 8), (4, 4)])
    full = rng.random() < 0.5
    routing = {k: list(range(1, outs + 1)) if full else sorted(rng.sample(range(1, outs + 1), rng.randint(1, outs)))
               for k in range(1, ins + 1)}
    return DspSpec(
        model=f"{prefix}-P{ins}{outs}-{i}", inputs=ins, outputs=outs,
        max_delay_ms=rng.choice([100.0, 200.0, 341.0, 500.0, 650.0, 1000.0]), routing=routing,
    )


def make_maker(name: str, seed: int, n_mixers: int = 4, n_wireless: int = 2, n_dsp: int = 2,
               p_drop: float = 0.35) -> Maker:
    rng = random.Random(seed)
    prefix = "".join(w[0] for w in name.replace("&", "").split())[:2].upper()
    maker = Maker(
        name=name,
        mixers=[_mixer(rng, prefix, i) for i in range(1, n_mixers + 1)],
        wireless=[_wireless(rng, prefix, i) for i in range(1, n_wireless + 1)],
        dsps=[_dsp(rng, prefix, i) for i in range(1, n_dsp + 1)],
    )
    drop_specs(maker, rng, p_drop)
    return maker


# 빼도 '판정 불가'가 되는 필드만. max_inputs는 None이 '확장 불가'라는 뜻도 있어 빼지 않는다.
DROPPABLE = {
    MixerSpec: ("aux_buses", "fx_racks", "matrices"),
    WirelessSpec: ("tuning_mhz", "group_channels"),
    DspSpec: ("max_delay_ms", "routing"),
}


def drop_specs(maker: Maker, rng: random.Random, p: float) -> None:
    """장비마다 확률 p로 사양 하나를 매뉴얼에서 뺀다 (None으로 바꾸고 기록)."""
    for spec in maker.mixers + maker.wireless + maker.dsps:
        if rng.random() < p:
            f = rng.choice(DROPPABLE[type(spec)])
            setattr(spec, f, None)
            maker.dropped.append((spec.model, f))


def maker_from_dict(d: dict) -> Maker:
    """truth.json 의 maker(=Maker.to_dict() 를 JSON으로 저장한 것)를 되살린다.
    JSON을 거치며 바뀐 것(튜플 → 리스트, 정수 키 → 문자열)을 원래대로 돌린다."""
    mixers = [MixerSpec(**{**m, "flows": {t: ChannelFlow(f["chain"], f["taps"]) for t, f in m["flows"].items()}})
              for m in d["mixers"]]
    wireless = [WirelessSpec(**{**w, "tuning_mhz": tuple(w["tuning_mhz"]) if w["tuning_mhz"] else None})
                for w in d["wireless"]]
    dsps = [DspSpec(**{**p, "routing": {int(k): v for k, v in p["routing"].items()} if p["routing"] else None})
            for p in d["dsps"]]
    return Maker(d["name"], mixers, wireless, dsps, [tuple(x) for x in d["dropped"]])
