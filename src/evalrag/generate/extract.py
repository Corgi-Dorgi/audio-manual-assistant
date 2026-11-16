"""'값만 읽고 판정은 코드' 구성(②c·③c·④c)의 추출 출력 파서와 장비 이름 거르기. 도메인 무관.

기대 형식: {"items": [{"device": 장비 이름, "name": 항목 이름, "value": 숫자 | true | false, "unit": 단위,
                      "doc": 문서, "page": 쪽}]}
- 모델은 라벨을 내지 않는다. 라벨은 도메인 판정 코드가 items로 계산한다.
- 장비 이름 규칙 (2026-11-16 결정): 항목의 device가 질문한 장비와 다르면 코드가 그 항목을 버린다.
  버린 결과 필요한 값이 없으면 그 조건은 '사양 없음'이 되어 판정 불가로 간다 (결합 규칙상 다른 조건이 불가면 불가).
  4주차 ②의 '지어냄' 29건 대부분이 함께 검색된 다른 장비의 값을 쓴 것이었다 (docs/W4_기준선.md 3절).
- 형식 오류: JSON이 없거나 items가 목록이 아니면 None → 채점기에서 형식 오류(오답).
  항목 하나가 깨진 것은 그 항목만 버리고 warnings에 적는다.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from evalrag.generate.parse import _THINK, _find_json, _number


@dataclass(frozen=True)
class Item:
    device: str
    name: str
    value: float | bool
    unit: str = ""
    doc: str | None = None
    page: int | None = None


def _bool(v) -> bool | None:
    if isinstance(v, bool):
        return v
    if isinstance(v, str) and v.strip().lower() in ("true", "yes", "맞음", "예", "false", "no", "틀림", "아니오"):
        return v.strip().lower() in ("true", "yes", "맞음", "예")
    return None


def parse_items(text: str | None) -> tuple[list[Item] | None, str | None, list[str]]:
    """(항목들, 형식 오류 사유, 경고). 항목들이 None이면 형식 오류."""
    if not text or not text.strip():
        return None, "빈 응답", []
    obj = _find_json(_THINK.sub("", text))
    if obj is None:
        return None, "JSON 없음", []
    raw = obj.get("items")
    if not isinstance(raw, list):
        return None, f"items가 목록이 아님: {type(raw).__name__}", []
    out, warn = [], []
    for it in raw:
        if not isinstance(it, dict) or not isinstance(it.get("name"), str):
            warn.append(f"항목 무시: {it!r}")
            continue
        v = it.get("value")
        if v is None:                      # "값 없음"으로 적은 항목 = 적지 않은 것과 같다
            continue
        val = _bool(v)
        if val is None:
            num = _number(v, it.get("unit"))
            if num is None:
                warn.append(f"값이 숫자·참거짓 아님: {it!r}")
                continue
            val, unit = num
        else:
            unit = ""
        try:
            page = int(it["page"]) if it.get("page") is not None else None
        except (TypeError, ValueError):
            page = None
            warn.append(f"쪽 번호 무시: {it.get('page')!r}")
        out.append(Item(str(it.get("device") or "").strip(), it["name"].strip(), val, unit,
                        str(it["doc"]).strip() if it.get("doc") else None, page))
    return out, None, warn


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip().upper()


def same_device(reported: str, asked: str) -> bool:
    """보고한 장비 이름에 질문한 장비 이름이 낱말로 들어 있으면 같은 장비.
    'Corvane Audio CA-M12X-2' 는 CA-M12X-2와 같고, 'CA-M12X-20'·'CA-M12X-1'·빈 이름은 다르다."""
    r, a = _norm(reported), _norm(asked)
    return bool(a) and re.search(rf"(?<![A-Z0-9-]){re.escape(a)}(?![A-Z0-9-])", r) is not None


def filter_device(items: list[Item], asked: str) -> tuple[list[Item], list[Item]]:
    """(남긴 항목, 버린 항목)."""
    kept = [it for it in items if same_device(it.device, asked)]
    return kept, [it for it in items if not same_device(it.device, asked)]


def name_on_page(asked: str, page_text: str) -> bool | None:
    """쪽 글자에 장비 이름이 있는가. 글자가 없는 쪽(그림만 있는 쪽)은 None(확인 불가). ②의 지표용."""
    if not page_text.strip():
        return None
    return same_device(page_text, asked)
