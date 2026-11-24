"""3주차: 개발 세트 문항 생성과 정답 분포표.

사용:  python scripts/make_questions.py [--set dev|H1|H2]
- 기본 dev: 개발 제조사(configs/sets.json 의 dev). 홀드아웃(data/holdout/)은 읽지 않는다.
- --set H1|H2 (7주차, 합격선 등록·코드 동결·봉인 확인 뒤에만): 같은 생성기, truth는 홀드아웃 폴더,
  시드는 data/holdout/SEEDS.json[세트] + 1000. 세트 경로는 domains/audio/sets.py.
- 결과: data/questions/<세트>.jsonl (git 제외, 다시 만들면 같은 결과)
        <분포 폴더>/<세트>_distribution.json · .md (정답 분포표, dev는 runs/W3_questions, H1·H2는 runs/W7_holdout)
- 여부형 정답 분포가 50:50 ± 5%p를 벗어나거나 할당량을 못 채우면 알리고 실패 코드로 끝난다.
"""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

from domains.audio import sets  # noqa: E402
from domains.audio.devices import maker_from_dict  # noqa: E402
from domains.audio.questions import generate  # noqa: E402
from evalrag.questions import balance_problems, distribution, markdown_table, save  # noqa: E402

CFG = json.loads((ROOT / "configs" / "sets.json").read_text(encoding="utf-8"))
Q_SEED_OFFSET = 1000   # 문항 시드 = 제조사 시드 + 1000 (매뉴얼 생성 난수와 겹치지 않게)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--set", default="dev", choices=sets.SETS)
    s = ap.parse_args().set
    questions, short = [], []
    for doc in sets.docs(s, CFG):
        truth = json.loads((doc.dir / "truth.json").read_text(encoding="utf-8"))
        maker = maker_from_dict(truth["maker"])
        qs, sh = generate(maker, doc.slug, truth["anchors"], sets.maker_seed(s, doc.name, CFG) + Q_SEED_OFFSET)
        questions += qs
        short += sh
    save(questions, sets.questions_path(s))
    dist = distribution(questions)
    per_doc = {d: distribution([q for q in questions if q.doc == d]) for d in sorted({q.doc for q in questions})}
    out = sets.distribution_dir(s)
    out.mkdir(parents=True, exist_ok=True)
    probs = balance_problems(questions) + [p for d, qs in per_doc.items()
                                          for p in balance_problems([q for q in questions if q.doc == d])]
    (out / f"{s}_distribution.json").write_text(json.dumps({"all": dist, "per_doc": per_doc, "shortfall": short,
                                                           "balance_problems": probs}, ensure_ascii=False, indent=1),
                                               encoding="utf-8")
    md = markdown_table(dist)
    (out / f"{s}_distribution.md").write_text(md + "\n", encoding="utf-8")
    print(md)
    print(f"\n판정 불가 비율 {dist['undetermined_rate']:.1%}")
    print("문항 틀:", dist["families"])
    for d, x in per_doc.items():
        print(d, x["n"], {t: v["n"] for t, v in x["by_type"].items()})
    if short or probs:
        print("\n문제:", *short, *probs, sep="\n  ")
        sys.exit(1)


if __name__ == "__main__":
    main()
