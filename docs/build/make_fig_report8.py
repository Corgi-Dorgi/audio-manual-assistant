"""종합보고 1~8주차용 그래프 3개 (우리 실행 수치만, 원본 매뉴얼·렌더링 이미지 없음).
수치 출처: docs/results/W6_compare.md, docs/W7_홀드아웃.md, docs/W8_현실확인_결과.md
실행: .venv/Scripts/python.exe docs/build/make_fig_report8.py  → docs/build/fig/*.png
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


def style(ax):
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    ax.spines["left"].set_color("#bbbbbb")
    ax.spines["bottom"].set_color("#bbbbbb")
    ax.tick_params(colors=SUB, labelsize=9)
    ax.yaxis.grid(True, color="#e6e6e6", linewidth=0.8)
    ax.set_axisbelow(True)


# 1) 개발 300문항: 구성별 전체 정답률과 치명 (두 그래프, 축 하나씩)
names = ["① 검색\n없음", "② 글\nLLM 판정", "②c 글\n코드 판정", "③c 캡션\n쪽 전체", "③c 캡션\n확대",
         "④c 그림\n쪽 전체", "④c 그림\n확대", "⑤ 구조\n쪽 전체", "⑤ 구조\n확대"]
acc = [10.7, 28.3, 77.0, 76.0, 70.7, 68.3, 70.7, 72.0, 90.3]
fatal = [0, 62, 20, 42, 42, 31, 34, 11, 13]
hi = {2, 8}
fig, (a1, a2) = plt.subplots(2, 1, figsize=(8.6, 6.4), sharex=True, gridspec_kw={"hspace": 0.32})
x = range(len(names))
a1.bar(x, acc, width=0.6, color=[BLUE if i in hi else "#a9c9f0" for i in x])
a1.axhline(37.0, color=GRAY, linestyle="--", linewidth=1)
a1.text(-0.35, 39, "최빈 기준선 37%", color=SUB, fontsize=8.5, ha="left")
for i, v in enumerate(acc):
    a1.text(i, v + 1.5, f"{v:.1f}", ha="center", fontsize=8.5, color=INK)
a1.set_ylim(0, 100)
a1.set_title("개발 300문항 — 전체 정답률 (%)", loc="left", fontsize=10.5, color=INK)
style(a1)
a2.bar(x, fatal, width=0.6, color=[ORANGE if i in hi else "#f8bf9f" for i in x])
for i, v in enumerate(fatal):
    a2.text(i, v + 1.2, str(v), ha="center", fontsize=8.5, color=INK)
a2.set_ylim(0, 75)
a2.set_title("개발 300문항 — 치명 건수 (정답 '불가'를 '가능'으로 답함, 적을수록 좋음)", loc="left",
             fontsize=10.5, color=INK)
a2.set_xticks(list(x))
a2.set_xticklabels(names, fontsize=8.5)
style(a2)
fig.savefig(os.path.join(OUT, "r8_dev_configs.png"), dpi=170, bbox_inches="tight")
plt.close(fig)

# 2) 단계별 증분 (전체 정답률 %p, 개발 300문항)
steps = ["① → ②\n글 검색", "② → ②c\n판정을 코드로", "②c → ③c\n캡션\n(쪽 전체)", "②c → ④c\n그림 직접\n(확대)",
         "②c → ⑤\n구조 추출\n(쪽 전체)", "②c → ⑤\n구조 추출\n(확대)"]
delta = [17.6, 48.7, -1.0, -6.3, -5.0, 13.3]
fig, ax = plt.subplots(figsize=(8.6, 3.6))
ax.bar(range(len(steps)), delta, width=0.6, color=[BLUE if d > 0 else ORANGE for d in delta])
ax.axhline(0, color="#888888", linewidth=0.9)
for i, d in enumerate(delta):
    ax.text(i, d + (1.4 if d > 0 else -4.2), f"{d:+.1f}", ha="center", fontsize=9, color=INK)
ax.set_xticks(range(len(steps)))
ax.set_xticklabels(steps, fontsize=8.5)
ax.set_ylim(-15, 56)
ax.set_title("단계별 전체 정답률 변화 (%p, 개발 300문항)", loc="left", fontsize=10.5, color=INK)
style(ax)
fig.savefig(os.path.join(OUT, "r8_steps.png"), dpi=170, bbox_inches="tight")
plt.close(fig)

# 3) 그림 문항(F) 정답률: 개발 → H1 → H2 → 현실
stages = ["개발\n(F 90)", "H1 홀드아웃\n(F 30)", "H2 새 양식\n(F 30)", "현실 매뉴얼\n(33, Claude 라벨)"]
c2c = [54.4, 50.0, 50.0, 51.5]
c5 = [91.1, 76.7, 0.0, 0.0]
fig, ax = plt.subplots(figsize=(8.6, 3.8))
ax.axhline(50, color=GRAY, linestyle="--", linewidth=1)
ax.text(2.5, 43.5, "우연 50%", color=SUB, fontsize=8.5, ha="center")
ax.plot(range(4), c2c, color=BLUE, linewidth=2, marker="o", markersize=7, label="②c 글만 (코드 판정)")
ax.plot(range(4), c5, color=ORANGE, linewidth=2, marker="s", markersize=7, label="⑤ 구조 추출 (그림 확대)")
for i, (a, b) in enumerate(zip(c2c, c5)):
    ax.text(i + 0.07, a + (3 if i else -7), f"{a:.1f}", fontsize=8.5, color=INK)
    ax.text(i + 0.07, b + 3, f"{b:.1f}", fontsize=8.5, color=INK)
ax.set_xticks(range(4))
ax.set_xticklabels(stages, fontsize=8.5)
ax.set_ylim(-5, 105)
ax.set_xlim(-0.3, 3.5)
ax.set_title("그림 문항(F) 정답률 (%) — 세트가 낯설어질수록", loc="left", fontsize=10.5, color=INK)
ax.legend(frameon=False, fontsize=8.5, loc="upper right")
style(ax)
fig.savefig(os.path.join(OUT, "r8_generalization.png"), dpi=170, bbox_inches="tight")
plt.close(fig)
print("written", OUT)
