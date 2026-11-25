"""8주차 현실 확인 세트: 사람이 라벨을 붙인 시트(data/real_check/label_sheet.csv) → 개발 F 문항과 같은 형식의 문항.

- 정답은 사람이 그림을 보고 붙인 label 칸(가능/불가)을 그대로 쓴다. 이 모듈은 정답을 계산하지 않는다.
- 문항 메타는 개발 F 문항(domains/audio/questions._figures)과 같은 모양이다. 그래야 평가 대상 시스템(동결)이
  고치지 않은 채 그대로 읽는다:
    meta = {"device": "<장비>|<그림 제목>", "figure": <그림 제목>, "check": <조건 문장>,
            "fig": {"family": "flow.<kind>", "send"/"block"/"first"/"then": …}}
  decide.read_items는 figure·check를, figread.graph_item은 device·figure·fig를 읽는다.
  블록 이름은 대문자로 바꿔 둔다 (figread.flow_check가 그래프의 블록을 대문자로 비교한다). 송출 이름은 flow_check가 대문자로 바꾼다.
- 조건 문장(check)은 질문 문장에서 '…흐름도 기준으로, ' 뒤 ~ ' 가능한가?' 앞을 그대로 떼어 쓴다 (개발 문항과 같은 문장 틀).
- 빼는 행: label이 비었거나 confidence가 '애매'인 행. 형식이 틀린 행은 오류로 멈춘다(조용히 빼지 않는다).
"""
from __future__ import annotations

import csv
import re
from dataclasses import dataclass, field
from pathlib import Path

from domains.audio.sets import REAL_DOCS
from evalrag.evaluate.risk import Gold
from evalrag.labels import Label
from evalrag.questions import Question

COLUMNS = ["qid", "product", "device", "doc", "page", "figure", "kind", "send", "block", "first", "then",
           "question", "label", "confidence", "figure_note", "verify"]
KINDS = {"prefader": ("send",), "through": ("send", "block"), "order": ("first", "then")}
LABELS = {"가능": Label.POSSIBLE, "불가": Label.IMPOSSIBLE}
_Q = re.compile(r"^(?P<device>.+?)의 '(?P<figure>.+?)' 흐름도 기준으로, (?P<check>.+?) 가능한가\?$")


class SheetError(ValueError):
    pass


@dataclass
class Result:
    questions: list[Question] = field(default_factory=list)
    skipped: dict[str, list[str]] = field(default_factory=lambda: {"라벨 없음": [], "애매": []})
    warnings: list[str] = field(default_factory=list)


def read_sheet(path: Path) -> list[dict]:
    with open(path, encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    if rows:
        missing = [c for c in COLUMNS if c not in rows[0]]
        if missing:
            raise SheetError(f"칸이 없다: {missing}")
    return [{k: (v or "").strip() for k, v in r.items() if k} for r in rows]


def build_text(device: str, figure: str, check: str) -> str:
    return f"{device}의 '{figure}' 흐름도 기준으로, {check} 가능한가?"


def _fig(r: dict) -> dict:
    kind = r["kind"]
    if kind not in KINDS:
        raise SheetError(f"{r['qid']}: kind는 {list(KINDS)} 중 하나: {kind!r}")
    fig = {"family": f"flow.{kind}"}
    for k in KINDS[kind]:
        if not r[k]:
            raise SheetError(f"{r['qid']}: kind={kind}에는 {k} 칸이 필요하다")
        fig[k] = r[k] if k == "send" else r[k].upper()
    return fig


def row_to_question(r: dict, label: Label) -> Question:
    """한 행 → 문항. label은 부르는 쪽이 정한다(실제 실행은 사람 라벨, --dry는 자리표시)."""
    if r["doc"] not in REAL_DOCS:
        raise SheetError(f"{r['qid']}: doc {r['doc']!r}는 sets.REAL_DOCS에 없다")
    try:
        page = int(r["page"])
    except ValueError:
        raise SheetError(f"{r['qid']}: page는 정수여야 한다: {r['page']!r}") from None
    m = _Q.match(r["question"])
    if not m:
        raise SheetError(f"{r['qid']}: 질문 문장이 틀과 다르다 (\"<장비>의 '<그림>' 흐름도 기준으로, <조건> 가능한가?\")")
    if (m["device"], m["figure"]) != (r["device"], r["figure"]):
        raise SheetError(f"{r['qid']}: 질문 문장의 장비·그림 제목이 device·figure 칸과 다르다")
    gold = Gold(label, {(r["doc"], page)}, {"figure"}, {}, True)
    meta = {"device": f"{r['device']}|{r['figure']}", "figure": r["figure"], "check": m["check"], "fig": _fig(r),
            "product": r["product"]}
    return Question(r["qid"], "F", meta["fig"]["family"], r["question"], gold, r["doc"], [], meta)


def convert(rows: list[dict], dry: bool = False) -> Result:
    """dry=True: 라벨을 보지 않고 모든 행을 형식만 확인한다(정답 자리에 '가능'을 임시로 넣음 — 채점에 쓰지 말 것)."""
    out, seen = Result(), set()
    for r in rows:
        if r["qid"] in seen:
            raise SheetError(f"qid 중복: {r['qid']}")
        seen.add(r["qid"])
        if dry:
            out.questions.append(row_to_question(r, Label.POSSIBLE))
            continue
        if not r["label"]:
            out.skipped["라벨 없음"].append(r["qid"])
            continue
        if r["confidence"] == "애매":
            out.skipped["애매"].append(r["qid"])
            continue
        if r["label"] not in LABELS:
            raise SheetError(f"{r['qid']}: label은 가능/불가 중 하나: {r['label']!r}")
        if r["confidence"] not in ("확실", ""):
            raise SheetError(f"{r['qid']}: confidence는 확실/애매 중 하나: {r['confidence']!r}")
        if not r["confidence"]:
            out.warnings.append(f"{r['qid']}: confidence가 비어 있어 '확실'로 본다")
        out.questions.append(row_to_question(r, LABELS[r["label"]]))
    return out
