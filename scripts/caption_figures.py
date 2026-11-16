"""5주차 ③c: 개발 매뉴얼의 그림 쪽마다 비전 모델로 설명문(캡션)을 만든다. 색인 전 1회.

사용:  python scripts/caption_figures.py [--crop]
  - 그림 쪽은 PDF에 이미지가 있는 쪽 (src/evalrag/ingest/figures.py). 정답 파일은 보지 않는다.
  - 기본은 (a) 쪽 전체 이미지, --crop은 (b) 그림 영역만 잘라 확대한 이미지 (계획서 2.3 입력 방식 비교)
  - 결과: runs/W5/captions/<프롬프트>[_crop]/<문서>.json  {쪽: 캡션}. 응답은 cache/ollama.sqlite에 캐시
  - 비전 모델(qwen2.5vl:7b)과 14b는 같이 안 올라가므로 이 스크립트를 먼저 다 돌린 뒤 run_baseline.py를 돌린다.
홀드아웃은 쓰지 않는다 (개발 문서 3개만).
"""
import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from evalrag.generate.cache import Cache  # noqa: E402
from evalrag.generate.ollama import Ollama  # noqa: E402
from evalrag.generate.prompt import Prompt  # noqa: E402
from evalrag.ingest.figures import figure_crops, figure_pages  # noqa: E402

VLM = "qwen2.5vl:7b"
DEV_DOCS = ["brisa_sonics", "corvane_audio", "hollin_pro"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--prompt", default="caption_v1")
    ap.add_argument("--crop", action="store_true")
    a = ap.parse_args()
    p = Prompt(a.prompt)
    oll = Ollama(Cache(ROOT / "cache" / "ollama.sqlite"))
    out = ROOT / "runs" / "W5" / "captions" / (a.prompt + ("_crop" if a.crop else ""))
    out.mkdir(parents=True, exist_ok=True)
    t0, stats = time.time(), []
    for d in DEV_DOCS:
        pdf = ROOT / "data" / "virtual" / d / "manual.pdf"
        imgs = figure_crops(pdf) if a.crop else {k: [v] for k, v in figure_pages(pdf).items()}
        caps = {}
        for page, ims in sorted(imgs.items()):
            text, meta = oll.chat(VLM, p.system, p.user.format(doc=d, page=page), images=ims, json_mode=False,
                                  options={"num_predict": 1500})
            caps[page] = text.strip()
            stats.append({"doc": d, "page": page, "images": len(ims), **meta})
            print(f"{d} p.{page}: {meta['초'] or 0:.1f}초 출력 {meta['출력토큰']}토큰 캐시={meta['캐시']}", flush=True)
        (out / f"{d}.json").write_text(json.dumps(caps, ensure_ascii=False, indent=1), encoding="utf-8")
    (out / "_stats.json").write_text(json.dumps(stats, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"쪽 {len(stats)}개, {time.time() - t0:.0f}초 → {out}")


if __name__ == "__main__":
    main()
