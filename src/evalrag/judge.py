"""조건 판정과 조건 결합 (docs/위험도_정의.md 1.1~1.2절). 도메인 무관.

조건은 두 종류다.
- Quantity(수량형): 필요량 r과 한도 s를 비교. 여유 (s-r)/s < 10%면 경계.
- Check(여부형): 맞다/틀리다만 있다. 경계가 없다.
사양이 매뉴얼에 없으면 limit=None / ok=None 으로 둔다 → 판정 불가.
"""
from __future__ import annotations

from dataclasses import dataclass

from evalrag.labels import Label

MARGIN = 0.10   # 경계 기준 여유 비율
_EPS = 1e-9     # r = 0.9s 처럼 여유가 정확히 10%인 경우의 부동소수 오차 흡수


@dataclass(frozen=True)
class Quantity:
    name: str
    required: float
    limit: float | None                 # None = 사양 없음
    expanded_limit: float | None = None  # 확장 장비를 붙였을 때의 한도 (없으면 None)
    unit: str = ""

    def judge(self) -> Label:
        if self.limit is None:
            return Label.UNDETERMINED
        if self.required <= self.limit:
            if self.limit <= 0:
                return Label.POSSIBLE
            margin = (self.limit - self.required) / self.limit
            return Label.POSSIBLE if margin >= MARGIN - _EPS else Label.BORDERLINE
        if self.expanded_limit is not None and self.required <= self.expanded_limit:
            return Label.BORDERLINE
        return Label.IMPOSSIBLE


@dataclass(frozen=True)
class Check:
    name: str
    ok: bool | None                      # None = 사양 없음

    def judge(self) -> Label:
        if self.ok is None:
            return Label.UNDETERMINED
        return Label.POSSIBLE if self.ok else Label.IMPOSSIBLE


Condition = Quantity | Check


def combine(labels: list[Label]) -> Label:
    """1) 불가가 하나라도 있으면 불가 2) 사양 없음이 있으면 판정 불가 3) 경계가 있으면 경계 4) 가능."""
    if not labels:
        raise ValueError("조건이 하나도 없다")
    for worst in (Label.IMPOSSIBLE, Label.UNDETERMINED, Label.BORDERLINE):
        if worst in labels:
            return worst
    return Label.POSSIBLE


def judge_all(conditions: list[Condition]) -> tuple[Label, list[tuple[str, Label]]]:
    """전체 라벨과 조건별 라벨(설명·디버깅용)을 돌려준다."""
    per = [(c.name, c.judge()) for c in conditions]
    return combine([lab for _, lab in per]), per
