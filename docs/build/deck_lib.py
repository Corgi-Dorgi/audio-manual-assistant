"""발표 자료(pptx) 공용 부품 — 2차 발표와 같은 Slidesgo 템플릿·글꼴(맑은 고딕)·색.

build_deck.py(기술용 덱)와 build_deck_easy.py(쉬운 설명 덱)가 함께 쓴다.
- Deck: 템플릿 열기, 표지·새 장·크레딧 장 채우기, 쓰지 않는 템플릿 장 지우기, 저장 후 검사
- 글상자·카드·표·화살표 같은 장 단위 그리기 함수
- 발표자 노트는 대본 md의 '## N. 제목' 절에서 읽는다(번호 없는 '## ' 절부터는 노트가 아님)
"""
import os
import re

from lxml import etree
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.text.text import _Paragraph
from pptx.util import Inches, Pt

HERE = os.path.dirname(os.path.abspath(__file__))
DOCS = os.path.dirname(HERE)
ROOT = os.path.dirname(DOCS)
FIG = os.path.join(HERE, 'fig')
DEFAULT_TMPL = os.path.join(ROOT, '..', 'Project2', 'docs', 'Electric Motors Manufacturing Company Profile by Slidesgo.pptx')

FONT = '맑은 고딕'
FONT_FILES = {False: r'C:\Windows\Fonts\malgun.ttf', True: r'C:\Windows\Fonts\malgunbd.ttf'}
DARK = '2E2E2E'; RED = 'EA5D59'; GREY = 'EEEEEE'; LINE = 'D9D9D9'; MUTED = '666666'; WHITE = 'FFFFFF'
ORANGE = 'F3E2D3'; BLUE = 'DCE5EF'; REDTINT = 'FBE4E3'; OK = '2E7D4F'; BODY = '4A4A4A'
SLIDE_W, SLIDE_H = 10.0, 5.625
C, L = PP_ALIGN.CENTER, PP_ALIGN.LEFT
NARROW_TITLE = ('CUSTOM_6', 'CUSTOM_7', 'TITLE_ONLY', 'SECTION_TITLE_AND_DESCRIPTION')


def read_notes(path):
    txt = open(path, encoding='utf-8').read()
    m = re.search(r'^## (?!\d+\. )', txt, flags=re.M)  # 번호 없는 절(예상 질문 등)은 노트에 넣지 않음
    if m:
        txt = txt[:m.start()]
    parts = re.split(r'^## (\d+)\. (.+)$', txt, flags=re.M)
    notes = {}
    for i in range(1, len(parts), 3):
        n, body = int(parts[i]), parts[i + 2]
        paras = [re.sub(r'\s*\n\s*', ' ', p).strip() for p in body.strip().split('\n\n')]
        notes[n] = '\n\n'.join(p for p in paras if p)
    return notes


def rgb(h):
    return RGBColor.from_string(h)


def style_run(r, size, bold=False, color=DARK):
    f = r.font
    f.size = Pt(size); f.bold = bold; f.italic = False
    f.color.rgb = rgb(color)
    f.name = FONT
    rPr = r._r.get_or_add_rPr()
    for tag in ('a:ea', 'a:cs'):
        el = rPr.find(qn(tag))
        if el is None:
            el = etree.SubElement(rPr, qn(tag))
        el.set('typeface', FONT)
    lat = rPr.find(qn('a:latin'))  # 스키마 순서: latin → ea → cs
    if lat is not None:
        rPr.remove(lat)
        rPr.find(qn('a:ea')).addprevious(lat)
    rPr.set('cap', 'none')
    rPr.set('lang', 'ko-KR')


def fill_tf(tf, paras, anchor=None, margins=None, wrap=True):
    """paras: [{runs:[(text,size,bold,color)], align, sb, sa, line, bullet}]"""
    tf.word_wrap = wrap
    if anchor is not None:
        tf.vertical_anchor = anchor
    if margins is not None:
        tf.margin_left, tf.margin_top, tf.margin_right, tf.margin_bottom = [Inches(m) for m in margins]
    body = tf._txBody
    for p in body.findall(qn('a:p')):
        body.remove(p)
    for pd in paras:
        p = body.add_p()
        para = _Paragraph(p, tf)
        para.alignment = pd.get('align', PP_ALIGN.LEFT)
        if pd.get('sb'):
            para.space_before = Pt(pd['sb'])
        if pd.get('sa'):
            para.space_after = Pt(pd['sa'])
        if pd.get('line'):
            para.line_spacing = pd['line']
        pPr = p.get_or_add_pPr()
        if pd.get('bullet'):
            pPr.set('marL', str(int(Inches(0.2)))); pPr.set('indent', str(-int(Inches(0.2))))
            etree.SubElement(pPr, qn('a:buFont')).set('typeface', 'Arial')
            etree.SubElement(pPr, qn('a:buChar')).set('char', '•')
        else:
            pPr.set('marL', '0'); pPr.set('indent', '0')
            etree.SubElement(pPr, qn('a:buNone'))
        for t, size, bold, color in pd['runs']:
            r = para.add_run(); r.text = t
            style_run(r, size, bold, color)
    return tf


def P(text, size, bold=False, color=DARK, **kw):
    d = {'runs': [(text, size, bold, color)]}
    d.update(kw)
    return d


def R(*runs, **kw):
    d = {'runs': list(runs)}
    d.update(kw)
    return d


def box(slide, x, y, w, h, fill=WHITE, line=LINE, shape=MSO_SHAPE.RECTANGLE, name=None, lw=0.75):
    s = slide.shapes.add_shape(shape, Inches(x), Inches(y), Inches(w), Inches(h))
    if fill:
        s.fill.solid(); s.fill.fore_color.rgb = rgb(fill)
    else:
        s.fill.background()
    if line:
        s.line.color.rgb = rgb(line); s.line.width = Pt(lw)
    else:
        s.line.fill.background()
    s.shadow.inherit = False
    if shape == MSO_SHAPE.ROUNDED_RECTANGLE:
        s.adjustments[0] = 0.08
    if name:
        s.name = name
    return s


def text(slide, x, y, w, h, paras, anchor=MSO_ANCHOR.TOP, margins=(0, 0, 0, 0), name=None):
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    fill_tf(tb.text_frame, paras, anchor, margins)
    if name:
        tb.name = name
    return tb


def card(slide, x, y, w, h, paras, fill=WHITE, line=LINE, anchor=MSO_ANCHOR.TOP, m=0.14, name=None,
         shape=MSO_SHAPE.RECTANGLE):
    s = box(slide, x, y, w, h, fill, line, shape=shape, name=name)
    fill_tf(s.text_frame, paras, anchor, (m, m, m, m))
    return s


def pill(slide, x, y, w, h, t, fill=GREY, size=10, color=DARK, align=PP_ALIGN.LEFT, name='Pill'):
    b = box(slide, x, y, w, h, fill, None, shape=MSO_SHAPE.ROUNDED_RECTANGLE, name=name)
    b.adjustments[0] = 0.5
    fill_tf(b.text_frame, [P(t, size, True, color, align=align)], MSO_ANCHOR.MIDDLE, (0.15, 0, 0.1, 0))
    return b


def arrow(slide, x, y, name='Arrow', rot=90, color=RED, w=0.08, h=0.12):
    a = slide.shapes.add_shape(MSO_SHAPE.ISOSCELES_TRIANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    a.rotation = rot
    a.fill.solid(); a.fill.fore_color.rgb = rgb(color); a.line.fill.background()
    a.name = name
    return a


def line(slide, x1, y1, x2, y2, color=DARK, width=2.0, name='Line', dash=False):
    """직선(연결선). 노선도·갈림길 그리기용."""
    c = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(x1), Inches(y1), Inches(x2), Inches(y2))
    c.line.color.rgb = rgb(color); c.line.width = Pt(width)
    if dash:
        ln = c.line._get_or_add_ln()
        etree.SubElement(ln, qn('a:prstDash')).set('val', 'dash')
    c.name = name
    return c


def table(slide, x, y, colw, rows, size=10, header_size=None, row_h=0.3, name=None, bold_first_col=False,
          col_align=None, hl_rows=(), hl_color=REDTINT):
    nrows, ncols = len(rows), len(rows[0])
    gf = slide.shapes.add_table(nrows, ncols, Inches(x), Inches(y), Inches(sum(colw)), Inches(row_h * nrows))
    if name:
        gf.name = name
    tbl = gf.table
    sid = tbl._tbl.tblPr.find(qn('a:tableStyleId'))
    if sid is not None:
        sid.text = '{5940675A-B579-460E-94D1-54222C63F5DA}'  # No Style, Table Grid
    tbl.first_row = True; tbl.horz_banding = False
    for i, w in enumerate(colw):
        tbl.columns[i].width = Inches(w)
    for ri, row in enumerate(rows):
        tbl.rows[ri].height = Inches(row_h)
        for ci, val in enumerate(row):
            c = tbl.cell(ri, ci)
            hdr = ri == 0
            bg = DARK if hdr else (hl_color if ri in hl_rows else (WHITE if ri % 2 else 'F6F6F6'))
            c.fill.solid(); c.fill.fore_color.rgb = rgb(bg)
            c.margin_left = c.margin_right = Inches(0.07); c.margin_top = c.margin_bottom = Inches(0.04)
            c.vertical_anchor = MSO_ANCHOR.MIDDLE
            al = col_align[ci] if (col_align and not hdr) else PP_ALIGN.LEFT
            runs = val if isinstance(val, list) else [(val, None)]
            para = {'runs': [], 'align': al}
            for t, b in runs:
                para['runs'].append((t, (header_size or size) if hdr else size,
                                     True if hdr else (b if b is not None else (bold_first_col and ci == 0)),
                                     WHITE if hdr else (RED if b == 'red' else DARK)))
            # b == 'red' → 굵게 + 빨강
            para['runs'] = [(t, sz, True if bb == 'red' else bb, col) for (t, sz, bb, col) in para['runs']]
            fill_tf(c.text_frame, [para])
            tcPr = c._tc.get_or_add_tcPr()
            for side in ('a:lnL', 'a:lnR', 'a:lnT', 'a:lnB'):
                ln = etree.SubElement(tcPr, qn(side)); ln.set('w', '6350')
                sf = etree.SubElement(ln, qn('a:solidFill'))
                etree.SubElement(sf, qn('a:srgbClr')).set('val', LINE)
            for fillel in tcPr.findall(qn('a:solidFill')):  # 스키마 순서: lnL..lnB 다음에 fill
                tcPr.remove(fillel); tcPr.append(fillel)
    return gf


def foot(slide, t, x=0.6, y=5.05, w=5.6, h=0.42):
    text(slide, x, y, w, h, [P(t, 8.5, False, MUTED, line=1.1)], name='Footnote')


def picture(slide, path, x, y, w, name):
    pic = slide.shapes.add_picture(path, Inches(x), Inches(y), width=Inches(w))
    pic.name = name
    pic.line.color.rgb = rgb(LINE); pic.line.width = Pt(0.75)
    return pic


class Deck:
    """템플릿 한 벌. 표지(템플릿 1장)와 크레딧(템플릿 20장)만 살리고, 본문은 새 장으로 만든다."""

    def __init__(self, template, notes_path):
        self.notes = read_notes(notes_path)
        self.prs = Presentation(template)
        self.lay = {l.name: l for l in self.prs.slide_layouts}
        tmpl_slides = list(self.prs.slides)
        self.cover_slide, self.thanks_slide = tmpl_slides[0], tmpl_slides[19]
        self.orig_ids = list(self.prs.slides._sldIdLst)

    def cover(self, title_lines, title_size, subtitle, eyebrow, pills, pill_w=3.3):
        s = self.cover_slide
        for sh in s.shapes:
            if sh.is_placeholder and sh.placeholder_format.idx == 0:
                sh.left, sh.top, sh.width, sh.height = Inches(0.78), Inches(1.05), Inches(3.95), Inches(1.75)
                fill_tf(sh.text_frame, [P(t, title_size, True, DARK) for t in title_lines],
                        MSO_ANCHOR.BOTTOM, (0.1, 0.05, 0.1, 0.05))
            elif sh.is_placeholder and sh.placeholder_format.idx == 1:
                sh.left, sh.top, sh.width, sh.height = Inches(0.78), Inches(2.88), Inches(3.95), Inches(0.8)
                fill_tf(sh.text_frame, [P(subtitle, 13, False, DARK, line=1.1)],
                        MSO_ANCHOR.TOP, (0.1, 0.05, 0.1, 0.05))
        text(s, 0.87, 0.62, 3.9, 0.28, [P(eyebrow, 10.5, True, RED)], name='Eyebrow')
        for i, t in enumerate(pills):
            pill(s, 0.87, 3.88 + i * 0.38, pill_w, 0.3, t, name='Pill %d' % (i + 1))
        s.notes_slide.notes_text_frame.text = self.notes[1]
        return s

    def new_slide(self, n, layout, title, eyebrow, title_size=22):
        s = self.prs.slides.add_slide(self.lay[layout])
        tph = None
        for ph in list(s.placeholders):
            if ph.placeholder_format.idx == 0 and tph is None:
                tph = ph
            else:
                ph._element.getparent().remove(ph._element)
        if tph is None:
            tph = s.shapes.add_textbox(Inches(0.79), Inches(0.49), Inches(8.43), Inches(0.63))
            tph.name = 'Title'
        tw = 4.88 if layout in NARROW_TITLE else 8.43
        tph.left, tph.top, tph.width, tph.height = Inches(0.79), Inches(0.49), Inches(tw), Inches(0.63)
        fill_tf(tph.text_frame, [P(title, title_size, True, DARK)], MSO_ANCHOR.TOP, (0.1, 0.1, 0.1, 0.1))
        if eyebrow:
            text(s, 0.89, 0.22, 6, 0.25, [P(eyebrow, 10.5, True, RED)], name='Eyebrow')
        s.notes_slide.notes_text_frame.text = self.notes[n]
        return s

    def thanks(self, n, title='감사합니다', sub='질문 받겠습니다'):
        s = self.thanks_slide
        for sh in list(s.shapes):
            if sh.is_placeholder and sh.placeholder_format.idx == 0:
                fill_tf(sh.text_frame, [P(title, 40, True, DARK)], MSO_ANCHOR.BOTTOM)
            elif sh.is_placeholder and sh.placeholder_format.idx == 1:
                fill_tf(sh.text_frame, [P(sub, 14, True, DARK)])
            elif sh.shape_id in (595, 614, 615, 620, 625):  # 템플릿의 연락처·아이콘 (2차와 같게 제거, 크레딧은 유지)
                sh._element.getparent().remove(sh._element)
        s.notes_slide.notes_text_frame.text = self.notes[n]
        return s

    def finish(self):
        """쓰지 않는 템플릿 장 제거, 표지 처음·크레딧 끝."""
        sldIdLst = self.prs.slides._sldIdLst
        keep_thanks = self.orig_ids[19]
        for sid in self.orig_ids[1:]:
            if sid is keep_thanks:
                continue
            self.prs.part.drop_rel(sid.rId); sldIdLst.remove(sid)
        sldIdLst.remove(keep_thanks); sldIdLst.append(keep_thanks)
        return self.prs
