"""믹서 채널 스트립 신호 흐름 그래프. 그림(render.py)과 정답(이 파일)이 같은 데이터에서 나온다.

구조: 처리 블록이 일렬로 이어진 체인 + 체인 중간에서 갈라지는 송출(AUX).
- 탭 위치 tap[send] = k 는 "체인의 k번째 블록 바로 뒤에서 갈라짐"을 뜻한다 (0 = 입력 바로 뒤).
- 그래프 추출 정확도(⑤)는 edges() 집합과 비교한다.
"""
from __future__ import annotations

import random
from dataclasses import dataclass, field

# 블록 순서 후보. 실제 콘솔마다 다이내믹·EQ 순서가 다르다는 점을 반영해 섞는다.
_ORDERS = [
    ["INPUT", "HPF", "GATE", "EQ", "COMP", "FADER", "MAIN"],
    ["INPUT", "HPF", "EQ", "COMP", "FADER", "MAIN"],
    ["INPUT", "HPF", "COMP", "EQ", "FADER", "MAIN"],
    ["INPUT", "GAIN", "HPF", "EQ", "DYN", "INSERT", "FADER", "MAIN"],
]


@dataclass
class ChannelFlow:
    chain: list[str]
    taps: dict[str, int] = field(default_factory=dict)   # 송출 이름 → 갈라지는 위치(체인 인덱스)

    def edges(self) -> set[tuple[str, str]]:
        e = {(a, b) for a, b in zip(self.chain, self.chain[1:])}
        e |= {(self.chain[k], s) for s, k in self.taps.items()}
        return e

    def index(self, block: str) -> int:
        return self.chain.index(block)

    def taps_before(self, send: str, block: str) -> bool:
        """송출이 block 앞(입력 쪽)에서 갈라지면 True. 예: AUX 1이 EQ 앞인가."""
        return self.taps[send] < self.index(block)

    def processed_by(self, send: str) -> list[str]:
        """송출 신호가 거치는 처리 블록 (입력 제외)."""
        return self.chain[1:self.taps[send] + 1]

    def to_dict(self) -> dict:
        return {"chain": self.chain, "taps": self.taps}


def make_channel_flow(rng: random.Random, n_sends: int = 3) -> ChannelFlow:
    chain = list(rng.choice(_ORDERS))
    fader = chain.index("FADER")
    # 송출 위치 후보: 입력 뒤 ~ 페이더 뒤(MAIN 앞). 프리·포스트가 고르게 나오도록 절반씩 뽑는다.
    pre = list(range(1, fader))          # 페이더 앞
    post = [fader]                        # 페이더 바로 뒤
    taps = {}
    for i in range(1, n_sends + 1):
        taps[f"AUX {i}"] = rng.choice(pre) if i % 2 else rng.choice(post + pre[-1:])
    return ChannelFlow(chain, taps)
