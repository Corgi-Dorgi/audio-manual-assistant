"""모델 출력 JSON 파서 (계획서 4.2절 형식). 도메인 무관.

기대 형식: {"label": "가능|경계|불가|판정 불가",
           "values": [{"name": ..., "value": 숫자, "unit": ...}],
           "evidence": [{"doc": ..., "page": 정수, "kind": "text|table|figure"}]}

형식 오류 규칙 (위험도_정의.md 4절 — 형식 오류는 오답):
- JSON을 찾지 못하거나 label이 없거나 알 수 없는 값이면 label=None → 채점기가 '형식 오류'로 센다.
- label은 읽혔는데 values·evidence 항목 일부가 깨졌으면 그 항목만 버리고 warnings에 적는다.
  버린 결과 근거가 모자라면 채점기에서 '근거 오류'가 된다 (라벨은 살린다).
관대하게 받는 것: 코드 블록(```json), JSON 앞뒤 설명문, <think> 블록, "48" 같은 문자열 숫자, "341 ms" 처럼 값에 붙은 단위,
values를 {이름: 값} 사전으로 준 경우, 영어 라벨 이름(POSSIBLE 등).
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field

from evalrag.evaluate.risk import Evidence
from evalrag.labels import Label

KINDS = {"text", "table", "figure"}
_NUM = re.compile(r"^\s*([-+]?\d+(?:\.\d+)?)\s*([^\d\s].*)?$")
_THINK = re.compile(r"<think>.*?</think>", re.S)


@dataclass
class Answer:
    label: Label | None
    values: dict[str, tuple[float, str]] = field(default_factory=dict)
    evidence: list[Evidence] = field(default_factory=list)
    error: str | None = None          # 형식 오류 사유 (label이 None일 때)
    warnings: list[str] = field(default_factory=list)
    raw: dict | None = None


def _find_json(text: str) -> dict | None:
    """문자열 안의 첫 JSON 객체. 앞뒤 설명문·코드 블록은 무시한다."""
    dec = json.JSONDecoder()
    for m in re.finditer(r"\{", text):
        try:
            obj, _ = dec.raw_decode(text, m.start())
        except json.JSONDecodeError:
            continue
        if isinstance(obj, dict):
            return obj
    return None


def _number(v, unit: str | None) -> tuple[float, str] | None:
    if isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        return float(v), (unit or "").strip()
    if isinstance(v, str):
        m = _NUM.match(v.replace(",", ""))
        if m:
            return float(m.group(1)), (unit or m.group(2) or "").strip()
    return None


def _values(raw, warn: list[str]) -> dict[str, tuple[float, str]]:
    if raw is None:
        return {}
    items = [{"name": k, "value": v} for k, v in raw.items()] if isinstance(raw, dict) else raw
    if not isinstance(items, list):
        warn.append("values가 목록이 아님")
        return {}
    out = {}
    for it in items:
        if not isinstance(it, dict) or not isinstance(it.get("name"), str):
            warn.append(f"values 항목 무시: {it!r}")
            continue
        num = _number(it.get("value"), it.get("unit"))
        if num is None:
            warn.append(f"values 숫자 아님: {it!r}")
            continue
        out[it["name"].strip()] = num
    return out


def _evidence(raw, warn: list[str]) -> list[Evidence]:
    if raw is None:
        return []
    if not isinstance(raw, list):
        warn.append("evidence가 목록이 아님")
        return []
    out = []
    for it in raw:
        try:
            doc, page, kind = str(it["doc"]).strip(), int(it["page"]), str(it["kind"]).strip().lower()
        except (KeyError, TypeError, ValueError):
            warn.append(f"evidence 항목 무시: {it!r}")
            continue
        if kind not in KINDS:
            warn.append(f"evidence 종류 알 수 없음: {kind}")
            continue
        out.append(Evidence(doc, page, kind))
    return out


def parse_answer(text: str | None) -> Answer:
    if not text or not text.strip():
        return Answer(None, error="빈 응답")
    obj = _find_json(_THINK.sub("", text))
    if obj is None:
        return Answer(None, error="JSON 없음")
    label = Label.parse(obj.get("label"))
    if label is None:
        return Answer(None, error=f"라벨 없음 또는 알 수 없음: {obj.get('label')!r}", raw=obj)
    warn: list[str] = []
    return Answer(label, _values(obj.get("values"), warn), _evidence(obj.get("evidence"), warn), None, warn, obj)
