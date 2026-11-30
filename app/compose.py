"""실시간 모드: 문항 틀(domains/audio/questions.py) 안에서 장비·조건을 바꿔 새 질문을 만든다. 개발 세트 장비만.

- 그림 문항(F): 생성기의 _figures가 흐름도마다 만드는 후보 전체(개발 300문항에 뽑히지 않은 것 포함)에서 고른다.
- 믹서 수량 문항(T): 생성기의 _mixer_qty에 '고른 요구량을 돌려주는' 난수 대역을 넣어 만든다.
  _mixer_qty는 요구량을 고른 뒤 정답 라벨을 판정 규칙(rules.judge)으로 다시 계산하므로, 라벨은 생성기와 같은 규칙이다.
- 문항 객체는 generate()의 마지막 단계와 같은 모양(Gold, '가능한가?' 붙임, meta.device)으로 만든다.
새 문항은 캐시에 없으므로 재생 모드에서는 풀 수 없다(개발 문항과 문장이 같으면 캐시에 있다).
"""
from __future__ import annotations

from app import data
from domains.audio.devices import maker_from_dict
from domains.audio.questions import MIXER_FIELDS, P, B, I, _figures, _mixer_qty
from evalrag.evaluate.risk import Gold
from evalrag.questions import Question


class _Fixed:
    """_pick_r가 부르는 randint(lo, hi)에 범위와 상관없이 고른 값을 돌려준다."""

    def __init__(self, r: int):
        self.r = r

    def randint(self, lo, hi):
        return self.r

    def random(self):
        return 1.0


def maker(doc: str):
    t = data.truth(doc)
    return maker_from_dict(t["maker"]), t["anchors"]


def mixers(doc: str) -> list[str]:
    return [m.model for m in maker(doc)[0].mixers]


def _to_question(c, doc: str, tag: str) -> Question:
    gold = Gold(c.label, c.pages, c.kinds, c.values, c.binary)
    return Question(f"live-{doc}-{c.qtype}-{tag}", c.qtype, c.family, c.text + " 가능한가?", gold, doc,
                    c.needed, {"device": c.device, **c.meta})


def figure_candidates(doc: str, model: str) -> list[Question]:
    """그 믹서 흐름도들의 그림 문항 후보 전체."""
    mk, anchors = maker(doc)
    spec = next(m for m in mk.mixers if m.model == model)
    return [_to_question(c, doc, f"{k:03d}") for k, c in enumerate(_figures(spec, doc, anchors), 1)]


def mixer_question(doc: str, model: str, fld: str, r: int) -> Question | None:
    """믹서 수량 문항 (fld: inputs·aux·fx·matrices, r: 요구량). 만들 수 없으면 None."""
    if fld not in MIXER_FIELDS or r < 1:
        return None
    mk, anchors = maker(doc)
    spec = next(m for m in mk.mixers if m.model == model)
    for target in (P, B, I):   # target은 요구량 범위만 정한다. 고른 값이 그대로 쓰이고 라벨은 규칙이 다시 계산
        c = _mixer_qty(_Fixed(r), spec, fld, target, doc, anchors)
        if c is not None:
            return _to_question(c, doc, f"{fld}{r}")
    return None
