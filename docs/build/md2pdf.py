"""간단한 Markdown -> PDF 변환 (2차 포트폴리오 PDF와 같은 스타일). argv: 입력 md, 출력 pdf"""
import os
import re
import sys

from reportlab.lib import colors
from reportlab.lib.fonts import addMapping
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Image, Paragraph, Preformatted, SimpleDocTemplate, Spacer, Table, TableStyle

SRC, OUT = sys.argv[1], sys.argv[2]

pdfmetrics.registerFont(TTFont("Malgun", r"C:\Windows\Fonts\malgun.ttf"))
pdfmetrics.registerFont(TTFont("MalgunBd", r"C:\Windows\Fonts\malgunbd.ttf"))
for b, i in [(0, 0), (1, 0), (0, 1), (1, 1)]:
    addMapping("Malgun", b, i, "MalgunBd" if b else "Malgun")

# 코드 블록(폴더 구조)용 한글 고정폭 글꼴: D2Coding(사용자 설치) -> 굴림체(Windows 기본) 순
MONO = "Mono"
for path, idx in [(os.path.expandvars(r"%LOCALAPPDATA%\Microsoft\Windows\Fonts\D2Coding-Ver1.3.2-20180524-all.ttc"), 0),
                  (r"C:\Windows\Fonts\gulim.ttc", 1)]:
    if os.path.exists(path):
        pdfmetrics.registerFont(TTFont(MONO, path, subfontIndex=idx))
        break
else:
    MONO = "Malgun"

INK = colors.HexColor("#111111")
GRAY = colors.HexColor("#555555")
HEAD_BG = colors.HexColor("#e7e7e7")
GRID = colors.HexColor("#8c8c8c")
BOX_BG = colors.HexColor("#f6f6f6")
CODE = colors.HexColor("#8a2d0f")

base = ParagraphStyle("base", fontName="Malgun", fontSize=9.6, leading=16.5, textColor=INK, wordWrap="CJK")
title = ParagraphStyle("title", parent=base, fontName="MalgunBd", fontSize=14, leading=21, spaceAfter=4)
h1 = ParagraphStyle("h1", parent=base, fontName="MalgunBd", fontSize=11.5, leading=18, spaceBefore=13,
                    spaceAfter=5, keepWithNext=1)
h2 = ParagraphStyle("h2", parent=base, fontName="MalgunBd", fontSize=10, leading=16, spaceBefore=7,
                    spaceAfter=3, keepWithNext=1)
body = ParagraphStyle("body", parent=base, spaceAfter=4)
bullet = ParagraphStyle("bullet", parent=base, leftIndent=24, bulletIndent=9, spaceAfter=2)
note = ParagraphStyle("note", parent=base, fontSize=8.8, leading=14.5, textColor=GRAY)
cell = ParagraphStyle("cell", parent=base, fontSize=8.7, leading=13.5)
headc = ParagraphStyle("headc", parent=cell, fontName="MalgunBd", alignment=1)
pre = ParagraphStyle("pre", parent=base, fontName=MONO, fontSize=8.4, leading=12.5)

W = A4[0] - 2 * 22 * mm


def inline(t):
    t = t.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    t = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", t)
    t = re.sub(r"`([^`]+)`", r'<font color="#8a2d0f">\1</font>', t)
    t = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", r'<link href="\2" color="#1a5fb4">\1</link>', t)
    return t


def box(flow):
    t = Table([[flow]], colWidths=[W])
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), BOX_BG), ("BOX", (0, 0), (-1, -1), 0.6, GRID),
                           ("LEFTPADDING", (0, 0), (-1, -1), 8), ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                           ("TOPPADDING", (0, 0), (-1, -1), 5), ("BOTTOMPADDING", (0, 0), (-1, -1), 6)]))
    return t


def table(rows):
    rows = [[c.strip() for c in r.strip().strip("|").split("|")] for r in rows]
    rows = [r for r in rows if not all(re.fullmatch(r":?-{2,}:?", c) for c in r)]
    n = len(rows[0])
    pad = 14  # 좌우 안쪽 여백 + 여유
    lens = [max(min(len(r[i]) if i < len(r) else 0, 60) for r in rows) + 4 for i in range(n)]
    widths = [W * x / sum(lens) for x in lens]
    # 최소 폭: 머리글 전체, 그리고 칸 안의 가장 긴 '단어'가 한 줄에 들어가게 (예: "텍스트 LLM"이 끊기지 않게)
    mins = []
    for i in range(n):
        m = pdfmetrics.stringWidth(rows[0][i], "MalgunBd", cell.fontSize) + pad
        for r in rows[1:]:
            text = (r[i] if i < len(r) else "").replace("**", "")
            # 짧은 칸(라벨 성격)은 통째로 한 줄, 긴 칸은 가장 긴 단어만 보장
            pieces = [text] if len(text) <= 12 else text.split()
            for word in pieces:
                m = max(m, pdfmetrics.stringWidth(word, "Malgun", cell.fontSize) + pad)
        mins.append(min(m, W * 0.4))
    for _ in range(5):  # 최소 폭을 보장하고 남는 폭을 나머지 칸에 비례 배분
        fixed = [i for i in range(n) if widths[i] < mins[i]]
        for i in fixed:
            widths[i] = mins[i]
        free = [i for i in range(n) if i not in fixed]
        rest = W - sum(widths[i] for i in fixed)
        tot = sum(widths[i] for i in free) or 1
        for i in free:
            widths[i] = widths[i] * rest / tot
    widths = [w * W / sum(widths) for w in widths]
    data = [[Paragraph(inline(c), headc) for c in rows[0]]]
    data += [[Paragraph(inline(r[i] if i < len(r) else ""), cell) for i in range(n)] for r in rows[1:]]
    t = Table(data, colWidths=widths, repeatRows=1)
    t.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.6, GRID), ("BACKGROUND", (0, 0), (-1, 0), HEAD_BG),
                           ("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("TOPPADDING", (0, 0), (-1, -1), 4),
                           ("BOTTOMPADDING", (0, 0), (-1, -1), 5)]))
    return t


story = []
# 맑은 고딕에 글리프가 없어 빈칸으로 나오는 문자를 바꾼다 (2026-11-09: −, ≈ 누락 확인)
MISSING_GLYPHS = {"−": "-", "≈": "~", "≤": "<=", "≥": ">="}
_text = open(SRC, encoding="utf-8").read()
for _bad, _good in MISSING_GLYPHS.items():
    _text = _text.replace(_bad, _good)
lines = _text.splitlines()
i = 0
while i < len(lines):
    ln = lines[i]
    s = ln.strip()
    if s.startswith("```"):
        j = i + 1
        while not lines[j].strip().startswith("```"):
            j += 1
        story.append(box(Preformatted("\n".join(lines[i + 1:j]), pre)))
        story.append(Spacer(1, 5))
        i = j + 1
        continue
    if s.startswith("|"):
        j = i
        while j < len(lines) and lines[j].strip().startswith("|"):
            j += 1
        story.append(table(lines[i:j]))
        story.append(Spacer(1, 6))
        i = j
        continue
    if s.startswith(">"):
        j = i
        buf = []
        while j < len(lines) and lines[j].strip().startswith(">"):
            buf.append(lines[j].strip().lstrip(">").strip())
            j += 1
        story.append(box(Paragraph(inline(" ".join(buf)), note)))
        story.append(Spacer(1, 6))
        i = j
        continue
    m = re.fullmatch(r"!\[([^\]]*)\]\(([^)]+)\)", s)
    if m:  # 이미지: md 파일 기준 상대 경로
        path = os.path.join(os.path.dirname(os.path.abspath(SRC)), m.group(2))
        img = Image(path)
        scale = min(W / img.imageWidth, 400 / img.imageHeight)  # 높이는 약 140mm까지
        img.drawWidth, img.drawHeight = img.imageWidth * scale, img.imageHeight * scale
        story.append(img)
        if m.group(1):
            story.append(Paragraph(inline(m.group(1)), note))
        story.append(Spacer(1, 6))
        i += 1
        continue
    if s in ("", "---"):
        i += 1
        continue
    if s.startswith("### "):
        story.append(Paragraph(inline(s[4:]), h2))
    elif s.startswith("## "):
        story.append(Paragraph(inline(s[3:]), h1))
    elif s.startswith("# "):
        story.append(Paragraph(inline(s[2:]), title))
    elif re.match(r"^\s*- ", ln):
        depth = (len(ln) - len(ln.lstrip())) // 2
        st = ParagraphStyle("b%d" % depth, parent=bullet, leftIndent=24 + 14 * depth,
                            bulletIndent=9 + 14 * depth)
        story.append(Paragraph(inline(s[2:]), st, bulletText="·" if depth == 0 else "–"))
    elif re.match(r"^\d+\. ", s):
        num, rest = s.split(". ", 1)
        story.append(Paragraph(inline(rest), bullet, bulletText=num + "."))
    else:
        story.append(Paragraph(inline(s), body))
    i += 1


def footer(c, doc):
    c.setFont("Malgun", 8)
    c.setFillColor(GRAY)
    c.drawCentredString(A4[0] / 2, 12 * mm, str(doc.page))


doc = SimpleDocTemplate(OUT, pagesize=A4, leftMargin=22 * mm, rightMargin=22 * mm, topMargin=20 * mm,
                        bottomMargin=20 * mm,
                        title=next((l[2:].strip() for l in lines if l.startswith("# ")), os.path.basename(SRC)),
                        author="김승현")
doc.build(story, onFirstPage=footer, onLaterPages=footer)
print("written", OUT)
