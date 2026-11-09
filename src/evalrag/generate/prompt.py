"""답변 프롬프트 파일(prompts/answer_vN.md)을 읽어 시스템·사용자 메시지를 만든다. 도메인 무관.

발췌 형식: 쪽마다 '[doc=<문서> page=<쪽>]' 머리 + 쪽 글자. 모델은 이 머리를 보고 evidence를 적는다.
발췌가 없으면(구성 ①) '(발췌 없음)'.
"""
from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]


class Prompt:
    def __init__(self, name: str = "answer_v1"):
        self.name = name
        raw = (ROOT / "prompts" / f"{name}.md").read_text(encoding="utf-8")
        parts = re.split(r"(?m)^=== (SYSTEM|USER) ===\s*$", raw)   # 줄 전체가 구분 표시일 때만 나눈다
        sec = dict(zip(parts[1::2], parts[2::2]))
        self.system, self.user = sec["SYSTEM"].strip(), sec["USER"].strip()

    def build(self, question: str, values_needed: list[dict], pages: list[tuple[str, int, str]]) -> tuple[str, str]:
        vals = "\n".join(f"- {v['name']}: {v['desc']}" for v in values_needed) or "(없음 — values는 빈 목록)"
        ctx = "\n\n".join(f"[doc={d} page={p}]\n{t.strip()}" for d, p, t in pages) or "(발췌 없음)"
        return self.system, self.user.format(question=question, values_needed=vals, context=ctx)
