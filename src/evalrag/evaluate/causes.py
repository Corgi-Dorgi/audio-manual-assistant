"""오답 원인 분류 (4주차). 도메인 무관 — 문항이 그림을 필요로 하는지는 호출하는 쪽이 알려 준다.

오답(정답·근거 오류가 아닌 것)마다 원인 하나를 앞에서부터 처음 맞는 것으로 정한다.
  형식        출력 JSON에서 라벨을 못 읽음
  검색 실패    정답 근거 쪽이 발췌에 하나도 없음 (발췌가 없는 구성 ①은 '발췌 없음')
  그림 필요    판정에 그림 정보가 필요한 문항 (F 전부, TF 중 표만으로 정해지지 않는 것). 글만 보는 구성의 구조적 한계
  그림 읽기 실패  같은 문항인데 그림을 읽는 구성(④c·⑤, reads_figure=True)에서 틀림 — 그림을 봤는데 못 읽음 (6주차)
  지어냄      정답이 판정 불가(사양 없음)인데 사양이 있는 것처럼 판정함
  읽기 실패    판정에 필요한 사양 값을 빠뜨리거나 틀리게 읽음
  판단 실패    값은 모두 맞게 읽었는데 라벨이 틀림 (규칙 적용 실패)
코드 판정 구성(code_judged=True, ②c부터)에서는 라벨을 코드가 계산하므로 판단 실패가 생길 수 없다.
값이 모두 맞는데 틀렸다면 정답 값에 없는 참·거짓 항목(경로표의 경로 등)을 잘못 읽은 것이므로 '읽기 실패'로 센다.
(코드 판정 규칙 자체는 tests/test_code_judge.py가 정답 값으로 300문항 정답을 모두 재현하는지로 확인한다.)
"""
from __future__ import annotations

from evalrag.evaluate.risk import CORRECT, EVIDENCE_ERROR, FORMAT_ERROR, Gold, value_matches
from evalrag.labels import Label

CAUSES = ["형식", "발췌 없음", "검색 실패", "그림 필요", "그림 읽기 실패", "지어냄", "읽기 실패", "판단 실패"]


def cause(cat: str, gold: Gold, values: dict, context_pages: list[tuple[str, int]] | None,
          needs_figure: bool, code_judged: bool = False, reads_figure: bool = False) -> str | None:
    """정답이면 None. context_pages가 None이면 검색 없는 구성."""
    if cat in (CORRECT, EVIDENCE_ERROR):
        return None
    if cat == FORMAT_ERROR:
        return "형식"
    if context_pages is None:
        return "발췌 없음"
    if not gold.pages & set(context_pages):
        return "검색 실패"
    if needs_figure:
        return "그림 읽기 실패" if reads_figure else "그림 필요"
    if gold.label == Label.UNDETERMINED:
        return "지어냄"
    for name, (gv, gu, integer) in gold.values.items():
        if name not in values or not value_matches((gv, gu), values[name], integer):
            return "읽기 실패"
    return "읽기 실패" if code_judged else "판단 실패"
