"""장비군별 판정 규칙: 질문의 요구사항 + 장비 사양 → 조건 목록 (docs/위험도_정의.md 1.3절).

결합 규칙(불가 > 판정 불가 > 경계 > 가능)과 경계 여유 10%는 evalrag.judge가 맡는다.
"""
from __future__ import annotations

from dataclasses import dataclass

from domains.audio.devices import DspSpec, MixerSpec, WirelessSpec
from evalrag.judge import Check, Condition, Quantity, judge_all
from evalrag.labels import Label


@dataclass(frozen=True)
class MixerReq:
    inputs: int = 0
    aux: int = 0
    fx: int = 0
    matrices: int = 0


@dataclass(frozen=True)
class WirelessReq:
    units: int
    group: str
    freq_mhz: float


@dataclass(frozen=True)
class DspReq:
    inputs: int = 0
    outputs: int = 0
    delay_ms: float = 0.0
    route: tuple[int, int] | None = None   # (입력, 출력) 경로가 있어야 함


def mixer_conditions(spec: MixerSpec, req: MixerReq) -> list[Condition]:
    conds: list[Condition] = []
    if req.inputs:
        # 확장 장비(스테이지박스)로만 되는 경우는 경계 — expanded_limit 로 표현
        conds.append(Quantity("입력 채널", req.inputs, spec.local_inputs, spec.max_inputs, "ch"))
    if req.aux:
        conds.append(Quantity("AUX 버스", req.aux, spec.aux_buses, unit="bus"))
    if req.fx:
        conds.append(Quantity("FX 랙", req.fx, spec.fx_racks, unit="rack"))
    if req.matrices:
        conds.append(Quantity("매트릭스", req.matrices, spec.matrices, unit="bus"))
    return conds


def wireless_conditions(spec: WirelessSpec, req: WirelessReq) -> list[Condition]:
    if spec.tuning_mhz is None:
        in_range = None
    else:
        lo, hi = spec.tuning_mhz
        in_range = lo <= req.freq_mhz <= hi
    if spec.group_channels is None:
        limit = None
    else:
        limit = spec.group_channels.get(req.group, 0)  # 없는 그룹 = 그 그룹으로는 0대
    return [
        Check("튜닝 범위", in_range),
        Quantity(f"{req.group} 그룹 호환 채널", req.units, limit, unit="대"),
    ]


def dsp_conditions(spec: DspSpec, req: DspReq) -> list[Condition]:
    conds: list[Condition] = []
    if req.inputs:
        conds.append(Quantity("입력", req.inputs, spec.inputs, unit="ch"))
    if req.outputs:
        conds.append(Quantity("출력", req.outputs, spec.outputs, unit="ch"))
    if req.delay_ms:
        conds.append(Quantity("최대 딜레이", req.delay_ms, spec.max_delay_ms, unit="ms"))
    if req.route:
        i, o = req.route
        ok = None if spec.routing is None else o in spec.routing.get(i, [])
        conds.append(Check(f"경로 IN{i}→OUT{o}", ok))
    return conds


def judge(spec, req) -> tuple[Label, list[tuple[str, Label]]]:
    """사양 종류에 맞는 규칙을 골라 전체 라벨과 조건별 라벨을 돌려준다."""
    if isinstance(spec, MixerSpec):
        conds = mixer_conditions(spec, req)
    elif isinstance(spec, WirelessSpec):
        conds = wireless_conditions(spec, req)
    elif isinstance(spec, DspSpec):
        conds = dsp_conditions(spec, req)
    else:
        raise TypeError(type(spec))
    return judge_all(conds)
