"""쉬운 설명 발표용 그래프 1개 — r8_generalization.png와 같은 수치를 쉬운 라벨로 다시 그림.
수치 출처: docs/종합보고_1-8주차.md 6절(그림 문항 정답률). 원본 매뉴얼·렌더링 이미지 없음.
실행: .venv/Scripts/python.exe docs/build/make_fig_easy.py  → docs/build/fig/easy_generalization.png
(기존 r8_*.png는 make_fig_report8.py가 만들며, 이 스크립트는 건드리지 않는다)
"""
import os

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

plt.rcParams["font.family"] = "Malgun Gothic"
plt.rcParams["axes.unicode_minus"] = False

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fig")
os.makedirs(OUT, exist_ok=True)
BLUE, ORANGE, GRAY, INK, SUB = "#257de0", "#f47230", "#9a9a9a", "#191919", "#666666"

stages = ["연습 시험\n(가상 설명서)", "처음 보는 시험지\n(새 회사)", "처음 보는\n그림 스타일", "진짜 설명서\n(33문제)"]
method_b = [54.4, 50.0, 50.0, 51.5]   # 방법 B: AI는 읽기만, 판단은 계산 프로그램 (그림은 못 봄)
method_c = [91.1, 76.7, 0.0, 0.0]     # 방법 C: 그림을 노선도처럼 받아 적기

fig, ax = plt.subplots(figsize=(8.6, 3.5))
ax.axhline(50, color=GRAY, linestyle="--", linewidth=1)
ax.text(2.5, 41, "동전 던지기 50점", color=SUB, fontsize=10, ha="center")
ax.plot(range(4), method_b, color=BLUE, linewidth=2.5, marker="o", markersize=8,
        label="방법 B: 판단은 계산 프로그램 (그림은 못 봄)")
ax.plot(range(4), method_c, color=ORANGE, linewidth=2.5, marker="s", markersize=8,
        label="방법 C: 그림을 노선도처럼 받아 적기")
for i, (b, c) in enumerate(zip(method_b, method_c)):
    ax.text(i, b - 9, f"{b:.0f}점", fontsize=11, color=BLUE, ha="center", fontweight="bold")
    ax.text(i, c + 4.5, f"{c:.0f}점", fontsize=11, color=ORANGE, ha="center", fontweight="bold")
ax.set_xticks(range(4))
ax.set_xticklabels(stages, fontsize=10.5, color=INK)
ax.set_ylim(-8, 108)
ax.set_xlim(-0.35, 3.5)
ax.set_yticks([0, 25, 50, 75, 100])
ax.set_title("그림 문제 점수 (100점 만점) — 처음 보는 것일수록", loc="left", fontsize=12, color=INK)
ax.legend(frameon=False, fontsize=10, loc="upper right")
for s in ("top", "right"):
    ax.spines[s].set_visible(False)
ax.spines["left"].set_color("#bbbbbb")
ax.spines["bottom"].set_color("#bbbbbb")
ax.tick_params(colors=SUB, labelsize=10)
ax.yaxis.grid(True, color="#e6e6e6", linewidth=0.8)
ax.set_axisbelow(True)
fig.savefig(os.path.join(OUT, "easy_generalization.png"), dpi=170, bbox_inches="tight")
plt.close(fig)
print("written", os.path.join(OUT, "easy_generalization.png"))
