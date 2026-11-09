"""1주차: 비전 모델 VRAM·속도, 텍스트 모델과 번갈아 적재할 때 지연 측정.

사용: python scripts/measure_vlm.py  (Ollama 서버가 떠 있어야 함: scripts/start_ollama.ps1)
결과: runs/W1_vlm/ 에 그림·JSON 저장, 요약은 표준 출력.
"""
import base64, io, json, subprocess, time
from pathlib import Path

import requests
from PIL import Image, ImageDraw, ImageFont

API = "http://127.0.0.1:11434/api"
VLM, LLM = "qwen2.5vl:7b", "qwen2.5:14b"
OUT = Path(__file__).resolve().parents[1] / "runs" / "W1_vlm"
FONT = r"C:\Windows\Fonts\malgun.ttf"


def draw_flow(path, scale=1.0):
    """가상 채널 스트립 신호 흐름도. AUX1은 EQ 앞(PRE), AUX2는 페이더 뒤(POST)에서 갈라진다."""
    W, H = int(1600 * scale), int(700 * scale)
    img = Image.new("RGB", (W, H), "white")
    d = ImageDraw.Draw(img)
    f = ImageFont.truetype(FONT, int(26 * scale))
    fs = ImageFont.truetype(FONT, int(18 * scale))
    names = ["INPUT", "HPF", "EQ", "COMP", "FADER", "MAIN L/R"]
    bw, bh, y = 170 * scale, 80 * scale, 200 * scale
    xs = [60 * scale + i * 255 * scale for i in range(len(names))]
    for x, n in zip(xs, names):
        d.rectangle([x, y, x + bw, y + bh], outline="black", width=3)
        d.text((x + bw / 2, y + bh / 2), n, fill="black", font=f, anchor="mm")
    for a, b in zip(xs, xs[1:]):
        d.line([a + bw, y + bh / 2, b, y + bh / 2], fill="black", width=3)
        d.polygon([(b, y + bh / 2), (b - 14 * scale, y + bh / 2 - 8 * scale), (b - 14 * scale, y + bh / 2 + 8 * scale)], fill="black")

    def tap(x_src, label, tag, x_box):
        ty = y + bh / 2
        d.ellipse([x_src - 7 * scale, ty - 7 * scale, x_src + 7 * scale, ty + 7 * scale], fill="black")
        by = 470 * scale
        d.line([x_src, ty, x_src, by + bh / 2, x_box, by + bh / 2], fill="black", width=2)
        d.rectangle([x_box, by, x_box + bw, by + bh], outline="black", width=3)
        d.text((x_box + bw / 2, by + bh / 2), label, fill="black", font=f, anchor="mm")
        d.text((x_src + 10 * scale, ty + 40 * scale), tag, fill="black", font=fs)

    gap = lambda i: xs[i] + bw + (xs[i + 1] - xs[i] - bw) / 2
    tap(gap(1), "AUX 1", "PRE", xs[2] + 60 * scale)       # HPF와 EQ 사이 → EQ 앞
    tap(gap(4), "AUX 2", "POST", xs[4] + 200 * scale)     # FADER와 MAIN 사이 → 페이더 뒤
    d.text((60 * scale, 60 * scale), "Fig. 3-2  Channel strip signal flow (virtual mixer VX-16)", fill="black", font=f)
    img.save(path)
    return img


def page_with_figure(fig, path):
    """A4 쪽 비율 페이지 안에 그림을 작게 넣은 '쪽 전체' 입력."""
    page = Image.new("RGB", (1240, 1754), "white")
    d = ImageDraw.Draw(page)
    f = ImageFont.truetype(FONT, 22)
    for i in range(14):
        d.text((90, 90 + i * 34), "3.2 Channel processing. Each input channel provides HPF, 4-band EQ, compressor and fader. " [: 60 + (i % 3) * 10], fill="gray", font=f)
    small = fig.resize((1060, int(1060 * fig.height / fig.width)))
    page.paste(small, (90, 620))
    for i in range(10):
        d.text((90, 1150 + i * 34), "Sends can be configured per bus. See Fig. 3-2 for tap positions."[: 50 + (i % 4) * 5], fill="gray", font=f)
    page.save(path)


def b64(p):
    return base64.b64encode(Path(p).read_bytes()).decode()


def vram():
    q = subprocess.run(["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader,nounits"], capture_output=True, text=True)
    return int(q.stdout.strip())


def unload_all():
    for m in (VLM, LLM):
        requests.post(f"{API}/generate", json={"model": m, "keep_alive": 0}, timeout=60)
    time.sleep(3)


def ask(model, prompt, image=None, tag=""):
    body = {"model": model, "prompt": prompt, "stream": False, "options": {"temperature": 0}}
    if image:
        body["images"] = [b64(image)]
    t0 = time.time()
    r = requests.post(f"{API}/generate", json=body, timeout=600).json()
    wall = time.time() - t0
    row = {
        "tag": tag, "model": model, "image": Path(image).name if image else None,
        "wall_s": round(wall, 2), "load_s": round(r.get("load_duration", 0) / 1e9, 2),
        "prompt_tokens": r.get("prompt_eval_count"), "prompt_s": round(r.get("prompt_eval_duration", 0) / 1e9, 2),
        "gen_tokens": r.get("eval_count"), "tok_per_s": round(r["eval_count"] / (r["eval_duration"] / 1e9), 1),
        "vram_mib": vram(), "answer": r["response"].strip()[:300],
    }
    print(json.dumps(row, ensure_ascii=False))
    return row


Q_PRE = "이 신호 흐름도에서 AUX 1 송출은 EQ 앞(PRE)에서 갈라지나, 뒤(POST)에서 갈라지나? 'PRE' 또는 'POST' 한 단어와 근거 한 문장으로 답해."
Q_POST = "이 신호 흐름도에서 AUX 2 송출은 FADER 앞에서 갈라지나, 뒤에서 갈라지나? '앞' 또는 '뒤' 한 단어와 근거 한 문장으로 답해."
Q_TXT = "디지털 믹서에서 프리 페이더 AUX와 포스트 페이더 AUX의 차이를 두 문장으로 설명해."

if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    fig = draw_flow(OUT / "flow_crop.png")           # 그림 영역만 (1600x700)
    page_with_figure(fig, OUT / "flow_page.png")     # 쪽 전체 (1240x1754, 그림은 축소)
    rows = []
    unload_all()
    rows.append({"tag": "idle", "vram_mib": vram()}); print(rows[-1])
    rows.append(ask(VLM, Q_PRE, OUT / "flow_crop.png", "VLM 첫 적재(cold), 그림 영역"))
    rows.append(ask(VLM, Q_POST, OUT / "flow_crop.png", "VLM warm, 그림 영역"))
    rows.append(ask(VLM, Q_PRE, OUT / "flow_page.png", "VLM warm, 쪽 전체"))
    rows.append(ask(VLM, Q_POST, OUT / "flow_page.png", "VLM warm, 쪽 전체"))
    for i in (1, 2):
        rows.append(ask(LLM, Q_TXT, None, f"전환 {i}: VLM → 14b"))
        rows.append(ask(VLM, Q_PRE, OUT / "flow_crop.png", f"전환 {i}: 14b → VLM"))
    ps = subprocess.run(["ollama", "ps"], capture_output=True, text=True, encoding="utf-8").stdout
    print(ps)
    (OUT / "results.json").write_text(json.dumps({"rows": rows, "ollama_ps": ps}, ensure_ascii=False, indent=2), encoding="utf-8")
