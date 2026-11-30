"""8주차 현실 확인 세트: 사람이 라벨을 붙인 시트 → data/questions/real.jsonl.

사용:  python scripts/make_real_questions.py [--sheet data/real_check/label_sheet.csv] [--dry]
- 정답 = 시트의 label 칸(가능/불가) 그대로. label이 비었거나 confidence가 '애매'인 행은 빼고 개수를 알린다.
- 형식이 틀린 행(질문 문장 틀, kind별 필요한 칸, 문서 이름)은 오류로 멈춘다. 변환 규칙은 domains/audio/real.py.
- --dry: 라벨을 보지 않고 모든 행의 형식만 확인한다. 결과는 runs/W8_real/dry/real.jsonl(정답 자리는 임시값 '가능')에만 쓴다.
  data/questions/real.jsonl은 건드리지 않는다.
- 결과 문항 분포(kind·제품·정답)는 standard output과 runs/W8_real/real_questions.json.
원본 매뉴얼(data/raw)은 열지 않는다. 시트와 문항 파일은 data/ 아래라 git에 들어가지 않는다.
"""
import argparse
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

from domains.audio import sets  # noqa: E402
from domains.audio.real import SheetError, convert, read_sheet  # noqa: E402
from evalrag.questions import save  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sheet", default=str(ROOT / "data" / "real_check" / "label_sheet.csv"))
    ap.add_argument("--dry", action="store_true")
    a = ap.parse_args()
    rows = read_sheet(Path(a.sheet))
    try:
        res = convert(rows, dry=a.dry)
    except SheetError as e:
        sys.exit(f"시트 오류: {e}")
    qs = res.questions
    out = sets.REAL_OUT / "dry" / "real.jsonl" if a.dry else sets.questions_path(sets.REAL)
    save(qs, out)
    dist = {"rows": len(rows), "kept": len(qs), "dry": a.dry,
            "skipped": {k: v for k, v in res.skipped.items()},
            "kind": dict(Counter(q.family for q in qs)),
            "product": dict(Counter(q.meta["product"] for q in qs)),
            "gold": None if a.dry else dict(Counter(q.gold.label.value for q in qs)),
            "warnings": res.warnings}
    if not a.dry:
        sets.REAL_OUT.mkdir(parents=True, exist_ok=True)
        (sets.REAL_OUT / "real_questions.json").write_text(json.dumps(dist, ensure_ascii=False, indent=1),
                                                           encoding="utf-8")
    print(f"시트 {len(rows)}행 → 문항 {len(qs)}개 ({'형식 확인만, 정답 없음' if a.dry else '정답 = 시트 label 칸'}) → {out}")
    for k, v in res.skipped.items():
        if v:
            print(f"  뺀 행 ({k}) {len(v)}: {', '.join(v)}")
    for w in res.warnings:
        print(f"  경고: {w}")
    print(f"  kind {dist['kind']}")
    print(f"  제품 {dist['product']}")
    if not a.dry:
        print(f"  정답 {dist['gold']}  (가능 비율 {dist['gold'].get('가능', 0) / max(1, len(qs)):.2f}, 우연 50%)")
        if len(qs) < 30:
            print(f"  주의: 문항 {len(qs)}개 — 목표 30개 미만")


if __name__ == "__main__":
    main()
