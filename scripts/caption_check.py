"""5주차 ③c 중간 지표: 캡션이 그림의 글자를 빠짐없이 옮겼는가 (점검표 3 — 여러 단계 처리의 중간 단계를 따로 잰다).

사용:  python scripts/caption_check.py caption_v1 caption_v1_crop   → runs/W5/captions/check.md
  - 개발 문서의 truth.json(정답 그래프)과 캡션을 비교한다. 홀드아웃은 쓰지 않는다.
  - 잰 것: 그림마다 (1) 장비 이름, (2) 그림 제목, (3) 본선 블록 이름, (4) 송출 이름이 캡션에 글자로 있는가,
    (5) 본선 블록이 캡션에 처음 나오는 순서가 실제 순서와 같은가.
  - 탭 위치(어느 블록 뒤에서 갈라지는가)는 자유 서술이라 글자 비교로 잴 수 없다 → ⑤의 그래프 추출 정확도에서 잰다.
  - 한 쪽에 그림이 둘이면 캡션 하나에 둘 다 들어 있다. 그래서 (3)~(5)는 같은 쪽의 다른 그림 글자와 섞일 수 있는 느슨한 지표다.
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEV_DOCS = ["brisa_sonics", "corvane_audio", "hollin_pro"]


def has(word, text):
    return re.search(rf"(?<![A-Za-z0-9]){re.escape(word)}(?![A-Za-z0-9])", text, re.I) is not None


def main(names):
    md = ["| 캡션 | 그림 | 장비 이름 | 그림 제목 | 본선 블록 (전체 대비) | 송출 이름 (전체 대비) | 블록 순서 일치 |",
          "|---|---|---|---|---|---|---|"]
    for name in names:
        n = dev = tit = blk = blk_n = snd = snd_n = order = 0
        for d in DEV_DOCS:
            truth = json.loads((ROOT / "data" / "virtual" / d / "truth.json").read_text(encoding="utf-8"))
            caps = json.loads((ROOT / "runs" / "W5" / "captions" / name / f"{d}.json").read_text(encoding="utf-8"))
            flows = {(m["model"], t): f for m in truth["maker"]["mixers"] for t, f in m["flows"].items()}
            for fig in truth["figures"]:
                cap = caps.get(str(fig["page"]), "")
                flow = flows[(fig["model"], fig["title"])]
                n += 1
                dev += has(fig["model"], cap)
                tit += fig["title"].lower() in cap.lower()
                blk += sum(has(b, cap) for b in flow["chain"])
                blk_n += len(flow["chain"])
                snd += sum(has(s, cap) for s in flow["taps"])
                snd_n += len(flow["taps"])
                pos = [m.start() for b in flow["chain"] if (m := re.search(rf"(?<![A-Za-z]){b}(?![A-Za-z])", cap, re.I))]
                order += len(pos) == len(flow["chain"]) and pos == sorted(pos)
        md.append(f"| {name} | {n} | {dev}/{n} | {tit}/{n} | {blk}/{blk_n} ({100 * blk / blk_n:.0f}%) | "
                  f"{snd}/{snd_n} ({100 * snd / snd_n:.0f}%) | {order}/{n} |")
    out = ROOT / "runs" / "W5" / "captions" / "check.md"
    out.write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md))


if __name__ == "__main__":
    main(sys.argv[1:] or ["caption_v1", "caption_v1_crop"])
