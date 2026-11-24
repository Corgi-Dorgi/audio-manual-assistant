"""세트(dev·H1·H2)별 입력·출력 경로를 한 곳에 모은다 (7주차 홀드아웃 실행 경로).

- dev: configs/sets.json 의 dev 제조사, 문서 data/virtual/<slug>/, 문항 data/questions/dev.jsonl.
  출력 폴더는 지금까지와 같다(문항 분포 runs/W3_questions, 그래프 runs/W6/graphs, 실행 runs/<구성의 run_dir>).
- H1·H2: 문서 data/holdout/<세트>/<slug>/, 문항 data/questions/<세트>.jsonl, 출력은 모두 runs/W7_holdout 아래.
이 모듈은 경로만 계산한다. 홀드아웃 파일을 여는 것은 maker_seed(홀드아웃)뿐이며, 부르는 쪽이 실행할 때만 연다.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SETS = ("dev", "H1", "H2")
HOLDOUT_OUT = ROOT / "runs" / "W7_holdout"


def _cfg() -> dict:
    return json.loads((ROOT / "configs" / "sets.json").read_text(encoding="utf-8"))


def slug(name: str) -> str:
    return name.lower().replace("&", "and").replace(" ", "_")


def check(s: str) -> str:
    if s not in SETS:
        raise ValueError(f"세트 이름은 {SETS} 중 하나: {s!r}")
    return s


@dataclass(frozen=True)
class Doc:
    name: str      # 제조사 이름
    slug: str      # 문서 이름 (문항의 doc)
    dir: Path      # manual.pdf · truth.json 이 있는 폴더


def docs(s: str, cfg: dict | None = None) -> list[Doc]:
    """세트의 문서들. dev는 configs/sets.json 순서(문항 파일 순서가 이것을 따른다)."""
    cfg = cfg or _cfg()
    if check(s) == "dev":
        return [Doc(m["name"], slug(m["name"]), ROOT / "data" / "virtual" / slug(m["name"])) for m in cfg["dev"]]
    h = cfg["holdout"][s]
    return [Doc(h["name"], slug(h["name"]), ROOT / "data" / "holdout" / s / slug(h["name"]))]


def docs_for(s: str, cfg: dict | None = None) -> list[tuple[str, Path]]:
    return [(d.slug, d.dir) for d in docs(s, cfg)]


def doc_dir(s: str, doc: str, cfg: dict | None = None) -> Path:
    """문서 이름(slug) → 폴더. 세트에 없는 문서면 오류 (다른 세트 문서를 섞어 쓰지 않게)."""
    for d in docs(s, cfg):
        if d.slug == doc:
            return d.dir
    raise KeyError(f"{doc!r}는 세트 {s}의 문서가 아니다")


def maker_seed(s: str, name: str, cfg: dict | None = None, seeds_file: Path | None = None) -> int:
    """매뉴얼 생성 시드. dev는 sets.json, 홀드아웃은 data/holdout/SEEDS.json[세트] (봉인 확인 뒤에만 부를 것)."""
    cfg = cfg or _cfg()
    if check(s) == "dev":
        return next(m["seed"] for m in cfg["dev"] if m["name"] == name)
    f = seeds_file or ROOT / "data" / "holdout" / "SEEDS.json"
    return int(json.loads(f.read_text(encoding="utf-8"))[s])


def questions_path(s: str) -> Path:
    return ROOT / "data" / "questions" / f"{check(s)}.jsonl"


def distribution_dir(s: str) -> Path:
    """문항 분포표 폴더. 파일 이름은 <세트>_distribution.{json,md}."""
    return ROOT / "runs" / "W3_questions" if check(s) == "dev" else HOLDOUT_OUT


def graphs_base(s: str) -> Path:
    """⑤ 그래프 추출 결과의 상위 폴더. 그 아래 <추출 이름>/<문서>.json."""
    return ROOT / "runs" / "W6" / "graphs" if check(s) == "dev" else HOLDOUT_OUT / "graphs" / s


def run_base(s: str, cfg_run_dir: str) -> Path:
    """구성 실행 결과의 상위 폴더. 그 아래 <구성>[_repR]/answers.jsonl, summary.json."""
    return ROOT / "runs" / cfg_run_dir if check(s) == "dev" else HOLDOUT_OUT / s


def result_dir(s: str) -> Path:
    """사전 등록 판정 결과 폴더 (judge_prereg.py)."""
    return HOLDOUT_OUT / check(s)
