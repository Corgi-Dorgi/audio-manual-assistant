"""발표 자료 검사 — 글자 넘침(맑은 고딕 글자 폭으로 줄 수 추정), 글꼴에 없는 글자, (선택) 금지어.

save_and_report(prs, out, notes, forbidden=None)가 저장·검사·대본 분량 출력을 하고 종료 코드(0/1)를 돌려준다.
"""
import re
import sys

from PIL import ImageFont

from deck_lib import FONT_FILES, SLIDE_H, SLIDE_W

_fonts = {}


def fnt(size, bold):
    k = (round(size * 10), bold)
    if k not in _fonts:
        _fonts[k] = ImageFont.truetype(FONT_FILES[bold], int(round(size * 10)))  # 0.1pt 단위
    return _fonts[k]


def width_pt(t, size, bold):
    return fnt(size, bold).getlength(t) / 10.0


LINE_H = 1.33   # 맑은 고딕 한 줄 높이 ≈ 글자 크기 × 1.33 (ascent + descent)
SAFETY = 1.03   # 렌더러 차이 여유


def para_lines(p, avail_w_pt):
    """단락을 어절 단위로 줄바꿈(긴 어절은 글자 단위)해 줄 수와 최대 글자 크기를 돌려준다."""
    runs = [(r.text, (r.font.size.pt if r.font.size else 18.0), bool(r.font.bold)) for r in p.runs]
    if not runs or not ''.join(t for t, _, _ in runs).strip():
        size = max([sz for _, sz, _ in runs], default=10.0)
        return 1, size
    size = max(sz for _, sz, _ in runs)
    marL = 0
    pPr = p._p.pPr
    if pPr is not None and pPr.get('marL'):
        marL = int(pPr.get('marL')) / 12700.0
    avail = avail_w_pt - marL
    toks = []
    for t, sz, b in runs:
        for piece in re.split(r'(\s+)', t):
            if piece:
                toks.append((piece, sz, b))
    lines, cur = 1, 0.0
    for piece, sz, b in toks:
        w = width_pt(piece, sz, b) * SAFETY
        if piece.isspace():
            cur += w
            continue
        if cur + w <= avail:
            cur += w
            continue
        if cur > 0:
            lines += 1; cur = 0.0
        while w > avail:  # 한 어절이 줄보다 길면 글자 단위로 끊김
            acc = ''
            for ch in piece:
                if width_pt(acc + ch, sz, b) * SAFETY > avail:
                    lines += 1; piece = piece[len(acc):]; break
                acc += ch
            w = width_pt(piece, sz, b) * SAFETY
        cur = w
    return lines, size


def text_height_pt(tf, avail_w_pt):
    total = 0.0
    for i, p in enumerate(tf.paragraphs):
        n, size = para_lines(p, avail_w_pt)
        ls = p.line_spacing if isinstance(p.line_spacing, float) else 1.0
        total += n * size * LINE_H * ls
        if i > 0 and p.space_before is not None:
            total += p.space_before.pt
        if p.space_after is not None:
            total += p.space_after.pt
    return total


def emu_pt(v):
    return v / 12700.0


def check(prs):
    problems = []
    for si, slide in enumerate(prs.slides, 1):
        for sh in slide.shapes:
            if sh.name.startswith('Google Shape'):
                continue  # 템플릿 장식(일부러 슬라이드 밖까지 걸침)
            if sh.left is not None and sh.width is not None:
                r, b = emu_pt(sh.left + sh.width) / 72, emu_pt(sh.top + sh.height) / 72
                if r > SLIDE_W + 0.01 or b > SLIDE_H + 0.01:
                    problems.append((si, sh.name, '슬라이드 밖 (%.2f, %.2f in)' % (r, b)))
            if getattr(sh, 'has_table', False) and sh.has_table:
                tbl = sh.table
                for ri, row in enumerate(tbl.rows):
                    for ci, cell in enumerate(row.cells):
                        w = emu_pt(tbl.columns[ci].width - cell.margin_left - cell.margin_right)
                        h_avail = emu_pt(row.height - cell.margin_top - cell.margin_bottom)
                        need = text_height_pt(cell.text_frame, w)
                        if need > h_avail + 0.5:
                            problems.append((si, '%s[%d,%d]' % (sh.name, ri, ci),
                                             '표 칸 넘침 %.0f > %.0f pt: %s' % (need, h_avail, cell.text_frame.text[:30])))
                continue
            if not sh.has_text_frame or not sh.text_frame.text.strip():
                continue
            tf = sh.text_frame
            if any(r.font.size is None for p in tf.paragraphs for r in p.runs):
                continue  # 템플릿 원문(크레딧 등): 크기를 상속받는 글상자는 건드리지 않았으므로 건너뜀
            w = emu_pt(sh.width - tf.margin_left - tf.margin_right)
            h_avail = emu_pt(sh.height - tf.margin_top - tf.margin_bottom)
            need = text_height_pt(tf, w)
            if need > h_avail + 0.5:
                problems.append((si, sh.name, '글 넘침 %.0f > %.0f pt: %s' % (need, h_avail, tf.text[:30].replace('\n', ' '))))
    return problems


def slide_texts(slide):
    texts = []
    for sh in slide.shapes:
        if getattr(sh, 'has_table', False) and sh.has_table:
            texts += [c.text for row in sh.table.rows for c in row.cells]
        elif sh.has_text_frame:
            texts.append(sh.text_frame.text)
    return texts


def glyph_check(prs):
    from fontTools.ttLib import TTFont
    cmap = set()
    for f in FONT_FILES.values():
        cmap |= set(TTFont(f, fontNumber=0)['cmap'].getBestCmap().keys())
    bad = []
    for si, slide in enumerate(prs.slides, 1):
        for t in slide_texts(slide):
            for ch in t:
                if not ch.isspace() and ord(ch) not in cmap and ch != '•':
                    bad.append((si, ch, 'U+%04X' % ord(ch)))
    return sorted(set(bad))


def forbidden_hits(text_, patterns):
    return [m.group(0) for pat in patterns for m in re.finditer(pat, text_)]


def forbidden_check(prs, patterns):
    """화면 글자와 발표자 노트에서 금지어를 찾는다. patterns: 정규식 목록."""
    bad = []
    for si, slide in enumerate(prs.slides, 1):
        for where, t in [('화면', '\n'.join(slide_texts(slide))),
                         ('노트', slide.notes_slide.notes_text_frame.text if slide.has_notes_slide else '')]:
            for hit in forbidden_hits(t, patterns):
                bad.append((si, where, hit))
    return bad


def save_and_report(prs, out, notes, forbidden=None):
    sys.stdout.reconfigure(encoding='utf-8')
    prs.save(out)
    print('saved', out, len(prs.slides), 'slides')
    probs = check(prs)
    glyphs = glyph_check(prs)
    for p in probs:
        print('OVERFLOW slide %d %s: %s' % p)
    for g in glyphs:
        print('GLYPH slide %d %s %s' % g)
    print('넘침 검사: %d건, 글꼴에 없는 글자: %d건' % (len(probs), len(glyphs)))
    bad = []
    if forbidden is not None:
        bad = forbidden_check(prs, forbidden)
        for b in bad:
            print('FORBIDDEN slide %d %s: %s' % b)
        print('금지어 검사(화면·노트): %d건' % len(bad))
    notes_chars = sum(len(notes[n]) for n in notes)
    notes_nospace = sum(len(re.sub(r'\s', '', notes[n])) for n in notes)
    print('대본: %d장, %d자(공백 포함) / %d자(공백 제외), 분당 300자 기준 약 %.1f분'
          % (len(notes), notes_chars, notes_nospace, notes_chars / 300))
    for n in sorted(notes):
        print('  %2d. %3d자 ≈ %2.0f초' % (n, len(notes[n]), len(notes[n]) / 5))
    return 1 if (probs or glyphs or bad) else 0
