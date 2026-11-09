"""data/raw 아래 원본 PDF의 SHA-256 전체 값을 출력한다 (data/SOURCES.md 대조용)."""
import hashlib
from pathlib import Path

RAW = Path(__file__).resolve().parents[1] / "data" / "raw"
for p in sorted(RAW.rglob("*.pdf")):
    print(hashlib.sha256(p.read_bytes()).hexdigest(), p.relative_to(RAW).as_posix())
