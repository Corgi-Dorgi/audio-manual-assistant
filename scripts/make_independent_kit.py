"""8주차 현실 확인 라벨의 독립 검증 키트: 다른 AI 도구에 넣을 블라인드 문항·프롬프트를 만든다.

사용:  python scripts/make_independent_kit.py [--sheet data/real_check/label_sheet.csv] [--out data/real_check/independent]
- 블라인드: 키트의 어떤 파일에도 라벨 시트의 label·confidence·figure_note·verify, 시스템 답, 점수를 넣지 않는다.
  시트에서 읽는 칸은 BLIND_COLUMNS뿐이다. 애매 문항도 포함해 41개 전부 내보낸다.
- 문항 순서는 고정 seed(SEED)로 섞는다. 제품별 프롬프트는 섞인 순서에서 그 제품만 골라 쓴다.
- 저작권: 원본 PDF·렌더링 이미지는 키트에 넣지 않는다. 사용자가 이미 받아 둔 원본에서 해당 쪽만 첨부하도록 안내한다.
- 출력 (data/ 아래라 git에 올라가지 않는다): README.md, prompt_<제품>.md ×6, prompt_all.md, questions_blind.csv,
  answers_template.csv, answers/ (도구 답을 저장할 곳)
결과 분석은 scripts/compare_independent.py.
"""
from __future__ import annotations

import argparse
import csv
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SEED = 20261130
BLIND_COLUMNS = ["qid", "product", "doc", "page", "figure", "question"]
FORBIDDEN_COLUMNS = ["label", "confidence", "figure_note", "verify"]

# 제품 키 → (시트 device, 문서 설명, 로컬 원본 경로, 내려받을 때 원래 파일명, 첨부할 쪽, 쪽 주의)
PRODUCTS = {
    "x32": ("X32", "Behringer X32 사용자 매뉴얼(User Manual)", "data/raw/behringer/behringer_x32_user-manual.pdf",
            "X32.pdf", 70, ""),
    "m32": ("M32", "Midas M32 사용자 매뉴얼(User Manual)", "data/raw/midas/midas_m32_user-manual.pdf",
            "M32_M_EN.pdf", 52, ""),
    "xr18": ("XR18", "Behringer X AIR(XR18/X18/XR16/XR12) 사용자 매뉴얼", "data/raw/behringer/behringer_xr18_user-manual.pdf",
             "XR18.pdf", 43, "44쪽은 XR16/XR12용이라 쓰지 않는다"),
    "flow8": ("FLOW 8", "Behringer FLOW 8 블록 다이어그램(Block Diagram, 1쪽짜리 별도 문서)",
              "data/raw/behringer/behringer_flow8_block-diagram.pdf", "BE-P0DNM-FLOW8-Block-Diagram.pdf", 1,
              "문서 전체가 1쪽이라 그대로 첨부"),
    "sq5": ("SQ-5", "Allen & Heath SQ-5 기술 데이터시트(Technical Datasheet)", "data/raw/allen_heath/ah_sq-5_datasheet.pdf",
            "SQ-5-Technical-Datasheet_G.pdf", 5, ""),
    "qu16": ("Qu-16", "Allen & Heath Qu-16 기술 데이터시트(Technical Datasheet v1.8)",
             "data/raw/allen_heath/ah_qu-16_datasheet.pdf", "Qu-16-v1.8-Chrome-Technical-Datasheet.pdf", 5, ""),
}
DEVICE_TO_KEY = {v[0]: k for k, v in PRODUCTS.items()}


def read_blind(sheet: Path) -> list[dict]:
    """시트에서 블라인드 칸만 읽는다. 라벨 칸은 읽은 즉시 버린다."""
    with open(sheet, encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    out = []
    for r in rows:
        b = {c: (r.get(c) or "").strip() for c in BLIND_COLUMNS}
        b["key"] = DEVICE_TO_KEY[(r.get("device") or "").strip()]
        out.append(b)
    for k, p in PRODUCTS.items():
        pages = {r["page"] for r in out if r["key"] == k}
        if pages and pages != {str(p[4])}:
            raise SystemExit(f"{k}: 시트의 쪽 {pages}가 키트 표의 {p[4]}쪽과 다르다")
    return out


def shuffled(rows: list[dict], seed: int = SEED) -> list[dict]:
    rows = sorted(rows, key=lambda r: r["qid"])
    random.Random(seed).shuffle(rows)
    return rows


RULES = """\
## 판정 규칙

1. **근거는 첨부한 그림뿐이다.** 매뉴얼 본문, 웹 검색, 제품에 대해 알고 있는 지식·상식은 쓰지 않는다.
2. 질문의 '<그림 제목>' 흐름도는 그림 속에서 그 이름이 붙은 채널 칸을 말한다. 질문 하나마다 그 칸의 채널 입력에서
   해당 송출(또는 블록)까지만 따라간다. 그림이 복잡해도 질문에 필요한 부분만 본다.
3. **다이어그램 읽는 법**
   - 본선: 채널 입력에서 출력 쪽으로 화살표로 이어진 줄이 채널 신호 경로다. 블록이 놓인 순서가 곧 처리 순서다.
   - 갈라지는 점: 송출선을 따라가 본선과 만나는 점을 찾는다. 그 점보다 입력 쪽(앞)에 있는 블록은 모두 거치고,
     출력 쪽(뒤)에 있는 블록은 거치지 않는다.
   - 탭 표시: 그림마다 표기 방식이 다르므로 범례부터 확인한다(PRE/POST 글자, 채운 점/빈 점, 점선/실선 등).
     표시가 없으면 갈라지는 점이 페이더 블록의 앞인지 뒤인지로 판단한다.
4. **질문 유형** (답은 '가능' 또는 '불가' 둘 중 하나. 중간값은 없다)
   - prefader — "…송출은 채널 페이더를 내려도 줄지 않아야 한다(페이더 앞 송출). 가능한가?"
     → 그 송출이 페이더 앞에서 갈라지면 가능, 페이더 뒤에서 갈라지면 불가.
   - through — "…송출 신호가 X를 거친 뒤에 나가야 한다. 가능한가?"
     → 갈라지는 점이 X보다 뒤이면 가능, X보다 앞이면 불가.
   - order — "채널 신호가 A를 먼저 거치고 그다음 B를 거쳐야 한다. 가능한가?"
     → 본선에서 A가 B보다 앞이면 가능, 뒤이면 불가.
5. **설정으로 바꿀 수 있으면 가능.** 실제 콘솔은 송출을 뽑는 위치나 블록 위치를 설정으로 고를 수 있는 경우가 많다.
   그림에 그런 선택이 그려져 있으면(선택 스위치, 탭 지점 목록, 같은 블록이 두 위치에 그려진 대체 경로 등)
   선택지 중 하나라도 조건을 만족하면 '가능'이다. 선택지 어디에도 조건을 만족하는 지점이 없으면 '불가'다.
   선택이 그려져 있지 않으면 그려진 고정 경로대로 판정한다.
6. **확신도(confidence)**
   - 확실: 그림에서 근거를 분명히 읽을 수 있다.
   - 애매: 질문에 필요한 근거가 그림에 그려져 있지 않거나, 선이 겹쳐 따라갈 수 없거나, 범례가 없어 표기를 해석할 수
     없거나, 규칙을 적용하는 방식이 둘 이상으로 읽힌다. 이때도 label에는 더 그럴듯한 쪽을 적고 confidence를 '애매'로
     한다. 억지로 '확실'을 붙이지 않는다.
   - 첨부 파일을 읽을 수 없거나 해당 칸을 찾지 못하면 evidence에 그렇게 적고 confidence를 '애매'로 한다.
"""

PRACTICE = """\
## 연습 예제 (가상 그림 — 실제 제품이 아니며 아래 질문과 상관없음. 규칙 이해용)

가상 그림 P (모노 입력 채널, 글자 표기):
`INPUT → HPF →[분기 a]→ EQ → COMP →[분기 b]→ FADER →[분기 c]→ MAIN`
- 분기 a에서 AUX 3이 갈라짐(표기 PRE), 분기 b에서 AUX 1(표기 PRE), 분기 c에서 AUX 2(표기 POST)

| 질문 | 답 | 이유 |
|---|---|---|
| AUX 1 송출은 채널 페이더를 내려도 줄지 않아야 한다(페이더 앞 송출). 가능한가? | 가능 | AUX 1은 COMP 뒤, FADER 앞에서 갈라진다 |
| AUX 3 송출 신호가 EQ를 거친 뒤에 나가야 한다. 가능한가? | 불가 | AUX 3은 HPF 바로 뒤에서 갈라진다. EQ는 갈라지는 점보다 뒤다 |
| AUX 2 송출은 채널 페이더를 내려도 줄지 않아야 한다. 가능한가? | 불가 | AUX 2는 FADER 뒤(POST)다 |
| 채널 신호가 HPF를 먼저 거치고 그다음 COMP를 거쳐야 한다. 가능한가? | 가능 | 본선에서 HPF가 COMP보다 앞이다 |
"""


def output_format(n: int) -> str:
    return f"""\
## 답 형식 (반드시 지킬 것)

- **CSV 코드 블록 하나만** 출력한다. 앞뒤에 설명·인사·요약을 쓰지 않는다.
- 첫 줄은 머리글 `qid,label,confidence,evidence` 그대로.
- 질문마다 한 줄, 질문 {n}개 모두. qid는 질문 목록의 것을 그대로 쓴다.
- label: `가능` 또는 `불가` (이 두 단어만. '가능함', '불가능' 같은 다른 표현 금지)
- confidence: `확실` 또는 `애매`
- evidence: 그림 속 근거 한 줄(어느 칸의 어느 블록·분기점·선택지·표기를 봤는지). **큰따옴표로 감싸고**, 안에
  큰따옴표와 줄바꿈을 쓰지 않는다.

형식 예시 (qid와 내용은 가짜):
```csv
qid,label,confidence,evidence
ABC-F-99,불가,확실,"(형식 예시) 송출 분기점이 해당 블록보다 앞에 있음"
```
"""


def question_table(rows: list[dict]) -> str:
    out = ["| qid | 질문 |", "|---|---|"]
    out += [f"| {r['qid']} | {r['question']} |" for r in rows]
    return "\n".join(out)


def prompt_product(key: str, rows: list[dict]) -> str:
    dev, title, _, _, page, _ = PRODUCTS[key]
    figs = sorted({r["figure"] for r in rows})
    return f"""\
# 블록 다이어그램 판독 — {dev}

당신은 디지털 오디오 믹서의 블록 다이어그램(신호 흐름도)을 읽는 검토자다. 이 대화에 첨부한 파일은
**{title}의 {page}쪽**(블록 다이어그램) 한 장이다. 첨부 파일에 그 쪽만 들어 있으면 그것이 {page}쪽이다.
아래 질문 {len(rows)}개의 조건이 이 그림 기준으로 '가능'인지 '불가'인지 판정하라.
질문이 가리키는 그림 속 채널 칸: {", ".join(f"'{f}'" for f in figs)}.

{RULES}
{PRACTICE}
## 질문 ({len(rows)}개)

{question_table(rows)}

{output_format(len(rows))}"""


def prompt_all(rows: list[dict]) -> str:
    att = ["| 첨부 | 제품 | 문서 | 쪽 |", "|---|---|---|---|"]
    for i, (k, p) in enumerate(PRODUCTS.items(), 1):
        att.append(f"| {i} | {p[0]} | {p[1]} | {p[4]} |")
    return f"""\
# 블록 다이어그램 판독 — 6개 제품

당신은 디지털 오디오 믹서의 블록 다이어그램(신호 흐름도)을 읽는 검토자다. 이 대화에 첨부한 파일 6개는 각 제품
문서의 블록 다이어그램 쪽 한 장씩이다. 질문마다 그 질문의 제품(질문 문장 맨 앞 장비 이름) 그림만 본다.
다른 제품의 그림을 섞어 쓰지 않는다. 아래 질문 {len(rows)}개의 조건이 '가능'인지 '불가'인지 판정하라.

{chr(10).join(att)}

{RULES}
{PRACTICE}
## 질문 ({len(rows)}개)

{question_table(rows)}

{output_format(len(rows))}"""


def readme(rows: list[dict]) -> str:
    by = {k: sum(r["key"] == k for r in rows) for k in PRODUCTS}
    tab = ["| 순서 | 프롬프트 파일 | 첨부할 원본(로컬) | 쪽 | 답 저장 파일 | 문항 |", "|---|---|---|---|---|---|"]
    for i, (k, p) in enumerate(PRODUCTS.items(), 1):
        note = f" ({p[5]})" if p[5] else ""
        tab.append(f"| {i} | `prompt_{k}.md` | `Project3/{p[2]}` (원래 이름 `{p[3]}`) | {p[4]}{note} | "
                   f"`answers/<도구>_{k}.csv` | {by[k]} |")
    return f"""\
# 독립 검증 키트 — 현실 확인 라벨을 다른 AI 도구로 다시 붙이기

이 폴더는 `scripts/make_independent_kit.py`로 만든다(seed {SEED}). 우리 라벨·확신도·근거 메모·시스템 답·점수는
**어디에도 들어 있지 않다**. 자세한 이유와 한계는 `docs/독립검증_안내.pdf`.

## 준비 (5분)
1. 도구를 하나 고른다(ChatGPT, Gemini 등). 도구 이름을 짧게 정한다: 예 `chatgpt`, `gemini` (영문 소문자, 밑줄 없이).
2. **기억 기능을 끈다.** 도구의 메모리/저장된 정보/대화 기록 참조 기능을 끄거나 '임시 채팅'을 쓴다.
   제품끼리, 그리고 이 프로젝트의 다른 대화와 섞이지 않게 하기 위해서다. (가능하면 '대화를 학습에 사용' 설정도 끈다.)
3. 첨부할 쪽만 PDF로 잘라 둔다: 원본 PDF를 브라우저(Edge/Chrome)로 열기 → 인쇄(Ctrl+P) → 대상 'PDF로 저장' →
   페이지 '사용자 지정'에 쪽 번호 입력 → 저장. 잘라 둔 파일은 이 폴더가 아닌 곳(예: 바탕화면 임시 폴더)에 두고 끝나면 지운다.
   도구가 PDF 그림을 못 읽으면 그 쪽을 화면에서 크게 확대해 캡처한 이미지를 대신 첨부한다.

## 제품별 6회 (각 5~10분) — 기본 방법
매번 **새 대화**를 연다. 이전 대화, 다른 제품의 답, 우리 라벨 이야기를 하지 않는다.

{chr(10).join(tab)}

각 회:
1. 새 대화를 열고 그 제품의 쪽 파일 하나를 첨부한다.
2. `prompt_<제품>.md`의 내용 **전체**를 복사해 붙여 넣고 보낸다. 덧붙이는 말은 쓰지 않는다.
3. 답으로 나온 CSV 코드 블록을 복사해 `answers/<도구>_<제품>.csv`로 저장한다(메모장 → 다른 이름으로 저장 → 인코딩 UTF-8).
   코드 블록 표시(```)나 앞뒤 설명이 섞여도 분석 스크립트가 걸러 낸다. 답이 잘려 일부 문항이 빠졌으면
   같은 대화에서 "빠진 qid만 같은 형식으로 이어서" 라고 한 번 요청해 이어 붙인다.
4. 도구가 형식을 지키지 않고 설명만 하면 "위 답 형식대로 CSV 코드 블록만 다시 출력"이라고 한 번만 요청한다.

## (선택) 한 번에 41문항 — `prompt_all.md`
새 대화 하나에 6개 쪽 파일을 모두 첨부하고 `prompt_all.md`를 붙여 넣는다. 답은 `answers/<도구>_all.csv`.
제품별 6회와 같은 도구로 하면 '한 번에 넣었을 때'가 따로 비교된다. 기본은 제품별 6회다(그림 한 장씩이라 더 정확하다).

## 끝나면
- 답 파일이 `answers/`에 있으면 총괄(Claude)에게 "독립 검증 답 저장했음"이라고 알린다. 그다음은 자동이다:
  `python scripts/compare_independent.py` → `runs/W8_real/independent_report.md`
- 손으로 적고 싶으면 `answers_template.csv`(qid 41개, 빈 칸)를 복사해 채워도 된다.

## 파일
- `questions_blind.csv` — 문항 41개(qid, product, doc, page, figure, question), 섞인 순서
- `prompt_<제품>.md` ×6, `prompt_all.md` — 붙여 넣을 완성 프롬프트
- `answers_template.csv` — `qid,label,confidence,evidence`
- `answers/` — 도구 답을 저장하는 곳
"""


def check_blind(texts: dict[str, str], sheet: Path) -> None:
    """키트 텍스트에 시트의 label 칸 밖 값(figure_note 등)이 새지 않았는지 확인한다."""
    with open(sheet, encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    leaks = []
    for r in rows:
        for c in ("figure_note", "verify"):
            v = (r.get(c) or "").strip()
            if len(v) >= 8:
                leaks += [f"{name}: {r['qid']}.{c}" for name, t in texts.items() if v in t]
    if leaks:
        raise SystemExit("블라인드 위반: " + "; ".join(leaks))


def build(sheet: Path, out: Path) -> dict[str, str]:
    rows = shuffled(read_blind(sheet))
    texts = {f"prompt_{k}.md": prompt_product(k, [r for r in rows if r["key"] == k]) for k in PRODUCTS}
    texts["prompt_all.md"] = prompt_all(rows)
    texts["README.md"] = readme(rows)
    check_blind(texts, sheet)
    out.mkdir(parents=True, exist_ok=True)
    (out / "answers").mkdir(exist_ok=True)
    for name, t in texts.items():
        (out / name).write_text(t, encoding="utf-8")
    with open(out / "questions_blind.csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(BLIND_COLUMNS)
        w.writerows([[r[c] for c in BLIND_COLUMNS] for r in rows])
    with open(out / "answers_template.csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["qid", "label", "confidence", "evidence"])
        w.writerows([[r["qid"], "", "", ""] for r in rows])
    return texts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sheet", default=str(ROOT / "data" / "real_check" / "label_sheet.csv"))
    ap.add_argument("--out", default=str(ROOT / "data" / "real_check" / "independent"))
    a = ap.parse_args()
    texts = build(Path(a.sheet), Path(a.out))
    for name, t in texts.items():
        print(f"{name}: {len(t)}자")
    print(f"→ {a.out}")


if __name__ == "__main__":
    sys.exit(main())
