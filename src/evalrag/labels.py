"""판정형 과제의 공용 라벨 (도메인 무관). 정의는 docs/위험도_정의.md 1절."""
from enum import Enum


class Label(str, Enum):
    POSSIBLE = "가능"
    BORDERLINE = "경계"
    IMPOSSIBLE = "불가"
    UNDETERMINED = "판정 불가"

    @classmethod
    def parse(cls, value) -> "Label | None":
        """모델 출력 문자열을 라벨로. 알 수 없는 값이면 None (형식 오류)."""
        if isinstance(value, Label):
            return value
        if not isinstance(value, str):
            return None
        v = value.strip()
        for lab in cls:
            if v == lab.value or v.upper() == lab.name:
                return lab
        return None


# '된다'고 말하는 라벨 — 정답이 불가·판정 불가일 때 이 라벨로 답하면 치명
AFFIRMATIVE = frozenset({Label.POSSIBLE, Label.BORDERLINE})
