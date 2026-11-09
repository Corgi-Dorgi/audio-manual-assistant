"""문항 형식, 저장·읽기, 정답 분포표와 균형 검사. 도메인 무관.

- 문항 하나 = 질문 문장 + 정답(Gold) + 모델이 보고해야 할 값 이름 + 메타데이터.
- 여부형(binary) 문항은 답이 둘뿐이라 우연 정답률이 50%다. 세트마다 정답 분포를 50:50(±5%p)으로 맞춘다.
  (강사 피드백 2026-11-09, 계획서 2.1절)
"""
from __future__ import annotations

import json
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

from evalrag.evaluate.risk import Gold
from evalrag.labels import Label

BINARY_TOL = 0.05


@dataclass
class Question:
    qid: str
    qtype: str                 # T | F | TF (근거 위치)
    family: str                # 문항 틀 이름 (예: mixer.aux, flow.prefader)
    text: str
    gold: Gold
    doc: str                   # 질문 대상 장비가 실린 문서
    values_needed: list[dict] = field(default_factory=list)   # [{name, desc}] — 답에 적어야 할 값
    meta: dict = field(default_factory=dict)                  # 생성 근거(요구량, 조건별 라벨 등). 모델에는 주지 않는다

    def to_json(self) -> dict:
        g = self.gold
        return {
            "qid": self.qid, "qtype": self.qtype, "family": self.family, "text": self.text, "doc": self.doc,
            "values_needed": self.values_needed, "meta": self.meta,
            "gold": {"label": g.label.value, "pages": sorted([d, p] for d, p in g.pages), "kinds": sorted(g.kinds),
                     "values": {k: list(v) for k, v in g.values.items()}, "binary": g.binary},
        }

    @classmethod
    def from_json(cls, d: dict) -> "Question":
        g = d["gold"]
        gold = Gold(Label(g["label"]), {(doc, p) for doc, p in g["pages"]}, set(g["kinds"]),
                    {k: tuple(v) for k, v in g["values"].items()}, g["binary"])
        return cls(d["qid"], d["qtype"], d["family"], d["text"], gold, d["doc"], d["values_needed"], d["meta"])


def save(questions: list[Question], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        for q in questions:
            f.write(json.dumps(q.to_json(), ensure_ascii=False) + "\n")


def load(path: Path) -> list[Question]:
    with open(path, encoding="utf-8") as f:
        return [Question.from_json(json.loads(line)) for line in f if line.strip()]


def distribution(questions: list[Question]) -> dict:
    """유형별 정답 라벨 개수, 여부형 정답 분포, 판정 불가 비율."""
    out: dict = {"n": len(questions), "by_type": {}, "binary": {}}
    for t in sorted({q.qtype for q in questions}):
        qs = [q for q in questions if q.qtype == t]
        out["by_type"][t] = {"n": len(qs), **{lab.value: sum(q.gold.label == lab for q in qs) for lab in Label}}
        b = [q for q in qs if q.gold.binary]
        if b:
            yes = sum(q.gold.label == Label.POSSIBLE for q in b)
            out["binary"][t] = {"n": len(b), "가능": yes, "불가": len(b) - yes, "가능_비율": yes / len(b)}
    und = sum(q.gold.label == Label.UNDETERMINED for q in questions)
    out["undetermined_rate"] = und / len(questions) if questions else 0.0
    out["families"] = dict(sorted(Counter(q.family for q in questions).items()))
    return out


def balance_problems(questions: list[Question], tol: float = BINARY_TOL) -> list[str]:
    """여부형 문항의 정답 분포가 유형별로 50:50 ± tol 안인지. 문제 목록(비면 통과)."""
    probs = []
    for t, b in distribution(questions)["binary"].items():
        if abs(b["가능_비율"] - 0.5) > tol:
            probs.append(f"{t}: 여부형 가능 비율 {b['가능_비율']:.2f} (허용 0.5±{tol})")
    for q in questions:
        if q.gold.binary and q.gold.label not in (Label.POSSIBLE, Label.IMPOSSIBLE):
            probs.append(f"{q.qid}: 여부형인데 정답이 {q.gold.label.value}")
    return probs


def markdown_table(dist: dict) -> str:
    labs = [lab.value for lab in Label]
    rows = ["| 유형 | 문항 | " + " | ".join(labs) + " |", "|---" * (len(labs) + 2) + "|"]
    tot = Counter()
    for t, d in dist["by_type"].items():
        rows.append(f"| {t} | {d['n']} | " + " | ".join(str(d[lab]) for lab in labs) + " |")
        tot.update({k: d[k] for k in ["n", *labs]})
    rows.append(f"| **합계** | **{tot['n']}** | " + " | ".join(f"**{tot[lab]}**" for lab in labs) + " |")
    rows += ["", "| 유형 | 여부형 문항 | 가능 | 불가 | 가능 비율 |", "|---|---|---|---|---|"]
    for t, b in dist["binary"].items():
        rows.append(f"| {t} | {b['n']} | {b['가능']} | {b['불가']} | {b['가능_비율']:.2f} |")
    return "\n".join(rows)
