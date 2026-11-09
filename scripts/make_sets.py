"""2주차: 가상 매뉴얼 세트 생성과 홀드아웃 봉인.

사용:
  python scripts/make_sets.py dev       # 개발 세트 (다시 만들어도 같은 결과)
  python scripts/make_sets.py holdout   # 홀드아웃 H1·H2 — 한 번만. 이미 있으면 거부한다

홀드아웃은 만든 뒤 내용을 출력하지 않고 해시만 docs/holdout_seal.md 에 남긴다.
합격선 등록(7주차) 전에는 열지 않으며, 테스트·개발에도 쓰지 않는다.
"""
import hashlib
import json
import secrets
import subprocess
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from domains.audio.devices import make_maker  # noqa: E402
from domains.audio.manual import build_manual  # noqa: E402
from domains.audio.render import DEV_STYLES, HOLDOUT_STYLES  # noqa: E402

CFG = json.loads((ROOT / "configs" / "sets.json").read_text(encoding="utf-8"))


def _slug(name: str) -> str:
    return name.lower().replace("&", "and").replace(" ", "_")


def _build(name: str, seed: int, styles, out_dir: Path) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    maker = make_maker(name, seed)
    meta = build_manual(maker, str(out_dir / "manual.pdf"), styles, seed)
    truth = {"maker": maker.to_dict(), "styles": list(styles), **meta}
    (out_dir / "truth.json").write_text(json.dumps(truth, ensure_ascii=False, indent=1), encoding="utf-8")
    return truth


def dev():
    summary = {}
    for m in CFG["dev"]:
        t = _build(m["name"], m["seed"], DEV_STYLES, ROOT / "data" / "virtual" / _slug(m["name"]))
        summary[m["name"]] = {
            "mixers": len(t["maker"]["mixers"]), "wireless": len(t["maker"]["wireless"]),
            "dsps": len(t["maker"]["dsps"]), "figures": len(t["figures"]),
            "styles": dict(Counter(f["style"] for f in t["figures"])),
            "dropped": len(t["maker"]["dropped"]),
        }
    total = Counter()
    for s in summary.values():
        total.update(s["styles"])
    summary["_style_total"] = dict(total)
    out = ROOT / "runs" / "W2_sets"
    out.mkdir(parents=True, exist_ok=True)
    (out / "dev_summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=1))


def _sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def holdout():
    base = ROOT / "data" / "holdout"
    if base.exists():
        sys.exit("data/holdout 이 이미 있다. 홀드아웃은 한 번만 만든다 (다시 만들면 봉인이 깨진다).")
    seeds = {}
    for key, h in CFG["holdout"].items():
        seeds[key] = secrets.randbelow(10**9)
        styles = DEV_STYLES if h["styles"] == "dev" else HOLDOUT_STYLES
        _build(h["name"], seeds[key], styles, base / key / _slug(h["name"]))
    (base / "SEEDS.json").write_text(json.dumps(seeds), encoding="utf-8")
    commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True,
                            text=True).stdout.strip()
    rows = [f"| `{p.relative_to(base).as_posix()}` | `{_sha(p)}` |" for p in sorted(base.rglob("*")) if p.is_file()]
    seal = ROOT / "docs" / "holdout_seal.md"
    seal.write_text(
        "# 홀드아웃 봉인 기록\n\n"
        f"- 생성: {datetime.now().isoformat(timespec='seconds')} · 생성기 커밋 `{commit}` · `scripts/make_sets.py holdout`\n"
        "- 위치: `data/holdout/` (git 제외). 시드는 무작위로 정해 `data/holdout/SEEDS.json`에만 있다.\n"
        "- **규칙:** 합격선을 `docs/prereg_H1.md`에 등록하고 코드를 동결(태그)하기 전에는 이 파일들을 열지 않는다. "
        "테스트·개발·문항 생성기 점검에도 쓰지 않는다. 연 뒤에는 해시가 아래와 같은지 먼저 확인한다.\n\n"
        "| 세트 | 제조사 | 목적 |\n|---|---|---|\n"
        + "".join(f"| {k} | {h['name']} | {h['purpose']} |\n" for k, h in CFG["holdout"].items())
        + "\n| 파일 | SHA-256 |\n|---|---|\n" + "\n".join(rows) + "\n",
        encoding="utf-8")
    print(f"홀드아웃 {len(rows)}개 파일 생성·봉인. 내용은 출력하지 않는다. 해시: docs/holdout_seal.md")


if __name__ == "__main__":
    {"dev": dev, "holdout": holdout}[sys.argv[1]]()
