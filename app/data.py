"""데모가 읽는 파일: 개발 문항, 저장된 실행 결과(runs/), 점수판 수치. 화면 코드 없음.

데이터 원칙 (2026-11-30 총괄 결정)
- 화면에 나오는 문서·그림은 개발 세트 가상 매뉴얼(Corvane·Hollin·Brisa)만. 세트 경로는 domains/audio/sets.py의 dev.
- 홀드아웃 H1·H2와 현실 확인 세트는 결과 파일(runs/W7_holdout, runs/W8_real)의 숫자만 읽는다.
  H1·H2 문항·문서(data/holdout), 실제 매뉴얼(data/raw), 라벨 키트(data/real_check)는 열지 않는다.
  예외: 현실 확인 문항 '문장'은 data/questions/real.jsonl에서 읽는다(문장·라벨만 표시, 쪽·그림은 표시하지 않음).
- 숫자는 결과 파일에서 읽는다. 결과 파일에 없는 수치만 출처 주석과 함께 적는다(OFFICIAL_H1_T_FATAL_MAX, KAPPA_CI).
"""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

from domains.audio import sets
from evalrag.questions import Question, load

ROOT = Path(__file__).resolve().parents[1]
DEV = "dev"
CONFIGS = ("c2c_text", "c5_graph_crop")          # 화면에서 따라가는 두 구성
CONFIG_NAMES = {                                 # 표시 이름 (docs/종합보고_1-8주차.md 2.1절과 같은 이름)
    "c1_none": "① 검색 없음", "c2_text": "② 글 RAG, LLM 판정", "c2c_text": "②c 글 RAG, 코드 판정",
    "c3c_caption": "③c 그림 캡션 (쪽 전체)", "c3c_caption_crop": "③c 그림 캡션 (그림 확대)",
    "c4c_image": "④c 그림 직접 (쪽 전체)", "c4c_image_crop": "④c 그림 직접 (그림 확대)",
    "c5_graph": "⑤ 구조 추출 (쪽 전체)", "c5_graph_crop": "⑤ 구조 추출 (그림 확대)",
}
FORBIDDEN = ("data/raw", "data/holdout", "data/real_check")   # 앱이 열면 안 되는 폴더 (tests/test_demo.py가 확인)

# 결과 파일에 없는 공식 수치 (출처 주석)
# H1 기준 4(표 문항 치명)의 공식 상한은 prereg 부록 A의 4건 이하. 동결된 judge_prereg 출력(prereg_result.json)은 5건으로
# 판정했다 → 종합보고 부록 A.2-1, docs/W7_홀드아웃.md. 결과(2건)는 어느 쪽이든 통과.
OFFICIAL_H1_T_FATAL_MAX = 4
# 현실 확인 kappa의 부트스트랩 95% 구간은 비교 스크립트 밖에서 계산 → docs/W8_현실확인_결과.md 8절, 종합보고 5.1절
KAPPA_CI = {"chatgpt": (0.61, 1.00), "chatgpt(한 번에)": (0.75, 1.00)}

# 대표 시연 문항 6개 (좋은 예만 고르지 않음. 근거: runs/W5/c2c_text, runs/W6/c5_graph_crop의 answers.jsonl)
RECOMMENDED = [
    ("corvane_audio-T-020", "표 문항, 둘 다 맞음", "AUX 11개 / 사양 12개 → 여유 8.3% < 10% → 경계. 10% 규칙을 코드가 계산하는 장면"),
    ("corvane_audio-F-055", "그림 문항, ②c 치명 → ⑤ 정답", "글만 보는 ②c는 탭 위치를 추측해 '가능'(치명), ⑤는 그래프에서 '불가'"),
    ("hollin_pro-TF-094", "표+그림, 그림 때문에 불가", "표만 보면 가능(입력 13/24). 흐름도 조건이 불가를 정함. ②c 치명, ⑤ 정답"),
    ("hollin_pro-T-036", "판정 불가가 정답", "FX 랙 사양이 매뉴얼에 없음 → 둘 다 '판정 불가'로 맞힘"),
    ("corvane_audio-F-056", "⑤가 치명을 낸 그림 문항", "그래프의 탭 위치를 한 블록 잘못 읽어 '가능'(치명). ②c는 추측이 우연히 맞음"),
    ("corvane_audio-T-036", "둘 다 치명 (무선 지어냄)", "사양이 없는 무선 장비에 다른 장비 값을 가져와 '가능'. 장비명 거르기를 통과한 남은 약점"),
]


def check_path(p: Path) -> Path:
    """앱이 읽는 모든 파일 경로를 여기에 통과시킨다. 금지 폴더면 오류."""
    rel = Path(p).resolve().as_posix()
    if any(f"/{x}/" in rel + "/" for x in FORBIDDEN):
        raise PermissionError(f"데모는 이 경로를 열지 않는다: {p}")
    return Path(p)


def _json(p: Path):
    return json.loads(check_path(p).read_text(encoding="utf-8"))


def _cfg(name: str) -> dict:
    return _json(ROOT / "configs" / f"{name}.json")


@lru_cache(maxsize=None)
def config(name: str) -> dict:
    return _cfg(name)


@lru_cache(maxsize=None)
def questions() -> tuple[Question, ...]:
    return tuple(load(check_path(sets.questions_path(DEV))))


def question(qid: str) -> Question:
    for q in questions():
        if q.qid == qid:
            return q
    raise KeyError(qid)


def dev_docs() -> list[str]:
    """run_baseline과 같은 문서 목록: 문항 doc 집합, 이름 순."""
    return sorted({q.doc for q in questions()})


def doc_pdf(doc: str) -> Path:
    return check_path(sets.doc_pdf(DEV, doc))


@lru_cache(maxsize=None)
def truth(doc: str) -> dict:
    """가상 매뉴얼 생성 기록(정답 사양·정답 흐름도). dev 전용."""
    return _json(sets.doc_dir(DEV, doc) / "truth.json")


def truth_flow(q: Question) -> dict | None:
    """문항의 정답 흐름도 {chain, after}. 그림 문항이 아니면 None."""
    if "figure" not in q.meta:
        return None
    dev = q.meta["device"].split("|")[0]
    for m in truth(q.doc)["maker"]["mixers"]:
        if m["model"] == dev:
            f = m["flows"][q.meta["figure"]]
            return {"chain": f["chain"], "after": {s: f["chain"][k] for s, k in f["taps"].items()}}
    return None


def run_dir(name: str, s: str = DEV) -> Path:
    return sets.run_base(s, config(name).get("run_dir", "W4_baseline")) / name


@lru_cache(maxsize=None)
def stored_rows(name: str) -> dict[str, dict]:
    """저장된 개발 실행 결과 {qid: 행}. 없으면 빈 dict."""
    p = run_dir(name) / "answers.jsonl"
    if not p.exists():
        return {}
    with open(check_path(p), encoding="utf-8") as f:
        return {r["qid"]: r for r in map(json.loads, filter(str.strip, f))}


def summary(name: str, s: str = DEV) -> dict | None:
    p = run_dir(name, s) / "summary.json"
    return _json(p) if p.exists() else None


def dev_table() -> list[dict]:
    """개발 300문항 구성별 점수 (runs/*/summary.json)."""
    out = []
    for name, label in CONFIG_NAMES.items():
        sm = summary(name)
        if not sm:
            continue
        bt = sm["by_type"]
        out.append({"구성": label, "전체": 100 * bt["ALL"]["accuracy"], "T": 100 * bt["T"]["accuracy"],
                    "F (우연 50)": 100 * bt["F"]["accuracy"], "TF": 100 * bt["TF"]["accuracy"],
                    "치명": bt["ALL"]["fatal"], "회피율": 100 * bt["ALL"]["avoid_rate"],
                    "최빈 기준선": 100 * bt["ALL"]["majority_baseline"]})
    return out


def prereg(s: str, name: str = "c5_graph_crop") -> dict | None:
    """홀드아웃 판정 결과 (runs/W7_holdout/<세트>/prereg_result[_c2c_text].json)."""
    f = "prereg_result.json" if name == "c5_graph_crop" else f"prereg_result_{name}.json"
    p = sets.result_dir(s) / f
    return _json(p) if p.exists() else None


def real_report() -> dict | None:
    p = sets.REAL_OUT / "report.json"
    return _json(p) if p.exists() else None


def independent_report() -> dict | None:
    p = sets.REAL_OUT / "independent_report.json"
    return _json(p) if p.exists() else None


def real_question_texts() -> list[dict]:
    """현실 확인 문항의 문장과 라벨만 (쪽·그림 정보는 버린다)."""
    p = sets.questions_path(sets.REAL)
    if not p.exists():
        return []
    out = []
    for q in load(check_path(p)):
        out.append({"qid": q.qid, "제품": q.meta.get("product", ""), "문항": q.text, "라벨(Claude)": q.gold.label.value})
    return out


def figure_paths() -> list[Path]:
    """종합보고 그래프 (우리 실행 수치만 그린 것)."""
    return sorted((ROOT / "docs" / "build" / "fig").glob("r8_*.png"))


def needed_files() -> dict[str, bool]:
    """재생 모드에 필요한 파일이 있는가 (클론만 했을 때 안내용)."""
    req = {"개발 문항 data/questions/dev.jsonl": sets.questions_path(DEV),
           "응답 캐시 cache/ollama.sqlite": ROOT / "cache" / "ollama.sqlite",
           "그래프 runs/W6/graphs/graph_v1_crop": sets.graphs_base(DEV) / "graph_v1_crop"}
    req |= {f"가상 매뉴얼 {d}": sets.doc_pdf(DEV, d.slug) for d in sets.docs(DEV)}
    req |= {f"저장 결과 runs/…/{n}": run_dir(n) / "answers.jsonl" for n in CONFIGS}
    return {k: Path(v).exists() for k, v in req.items()}
