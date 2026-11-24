"""7주차: 홀드아웃 파일의 SHA-256을 봉인 기록(docs/holdout_seal.md)과 대조한다.

사용:  python scripts/verify_seal.py
  - 합격선 등록(docs/prereg_H1.md)과 코드 동결 태그 뒤, 홀드아웃을 쓰기 전에 가장 먼저 실행한다.
  - 봉인 표의 파일마다 '일치 / 다름 / 없음'을 출력한다. 파일 내용은 출력하지 않는다.
  - 하나라도 다르거나 없으면(또는 표를 못 읽으면) 실패 코드 1로 끝난다 → 멈추고 기록 (prereg 6절 1).
"""
import hashlib
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SEAL = ROOT / "docs" / "holdout_seal.md"
HOLDOUT = ROOT / "data" / "holdout"
ROW = re.compile(r"^\|\s*`([^`]+)`\s*\|\s*`([0-9a-fA-F]{64})`\s*\|\s*$")


def parse_seal(text: str) -> dict[str, str]:
    """봉인 기록의 '| `파일` | `sha256` |' 행 → {data/holdout 기준 상대 경로: 해시(소문자)}."""
    out = {}
    for line in text.splitlines():
        m = ROW.match(line.strip())
        if m:
            if m.group(1) in out:
                raise ValueError(f"봉인 표에 같은 파일이 두 번 있다: {m.group(1)}")
            out[m.group(1)] = m.group(2).lower()
    return out


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def verify(expected: dict[str, str], base: Path) -> list[tuple[str, str]]:
    """[(파일, '일치'|'다름'|'없음')]."""
    res = []
    for rel, want in expected.items():
        p = base / rel
        if not p.is_file():
            res.append((rel, "없음"))
        else:
            res.append((rel, "일치" if sha256(p) == want else "다름"))
    return res


def main():
    expected = parse_seal(SEAL.read_text(encoding="utf-8"))
    if not expected:
        print("봉인 표를 읽지 못했다:", SEAL)
        sys.exit(1)
    res = verify(expected, HOLDOUT)
    for rel, st in res:
        print(f"{st}  {rel}")
    bad = [r for r, st in res if st != "일치"]
    if bad:
        print(f"\n봉인 불일치 {len(bad)}/{len(res)}개. 홀드아웃을 쓰지 말고 멈춘 뒤 기록한다.")
        sys.exit(1)
    print(f"\n봉인 일치 {len(res)}/{len(res)}개.")


if __name__ == "__main__":
    main()
