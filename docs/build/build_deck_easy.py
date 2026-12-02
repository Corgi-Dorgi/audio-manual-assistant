"""3차 A 발표 자료(pptx) — 쉬운 설명판(음향·AI를 모르는 사람용). 기술용 덱(build_deck.py)과 같은 템플릿·부품.

사용:
    .venv/Scripts/python.exe docs/build/build_deck_easy.py [출력.pptx] [--template 템플릿.pptx] [--notes 대본.md]
기본 출력: docs/발표자료_3차A_쉬운설명_김승현.pptx, 기본 대본: docs/발표대본_3차A_쉬운설명.md
- 수치는 docs/종합보고_1-8주차.md에서만. 말·큰 글씨는 반올림 정수 점수, 작은 글씨에 원래 수치.
- 실제 매뉴얼 그림 없음. 노선도는 도형으로 직접 그림(deck_draw.py), 그래프는 fig/easy_generalization.png(make_fig_easy.py).
- 빌드 끝에 넘침·글꼴·금지어(화면·노트) 검사, 문제가 있으면 종료 코드 1.
"""
import argparse
import os
import sys

from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR

from deck_check import save_and_report
from deck_draw import BRANCH, bars, route_map
from deck_lib import (BLUE, C, DARK, DEFAULT_TMPL, DOCS, FIG, GREY, LINE, MUTED, RED, REDTINT, WHITE, Deck, P, R,
                      arrow, box, card, foot, line, picture, table, text)

FORBIDDEN = [r'RAG', r'임베딩', r'BM25', r'벡터', r'프롬프트', r'파이프라인', r'홀드아웃', r'(?i)kappa', r'κ',
             r'회피율', r'(?<![A-Za-z])(?:TF|T|F)(?![A-Za-z])', r'[①-⑳]', r'(?i)prereg', r'(?i)freeze']

ap = argparse.ArgumentParser()
ap.add_argument('out', nargs='?', default=os.path.join(DOCS, '발표자료_3차A_쉬운설명_김승현.pptx'))
ap.add_argument('--template', default=DEFAULT_TMPL)
ap.add_argument('--notes', default=os.path.join(DOCS, '발표대본_3차A_쉬운설명.md'))
args = ap.parse_args()

D = Deck(args.template, args.notes)
new = D.new_slide
GREEN = '2E7D4F'
M = MSO_ANCHOR.MIDDLE


def stat(s, x, y, w, h, big, head, small, fill=WHITE, line_=LINE, big_color=RED, name='Stat'):
    return card(s, x, y, w, h, [P(big, 26, True, big_color), P(head, 12.5, True, DARK, sb=4, line=1.1),
                P(small, 10, False, MUTED, sb=4, line=1.15)], fill=fill, line=line_, name=name)


def band(s, y, t, size=14, fill=GREY, h=0.62, name='Band', m=0.16):
    return card(s, 0.6, y, 8.75, h, [P(t, size, True, DARK, line=1.15)], fill=fill, line=None, anchor=M,
                m=m, name=name)


# ================================================================ 1 표지
D.cover(['AI에게 음향 장비', '설명서를 읽혔더니'], 28, '표와 그림을 근거로 “이 장비로 이게 되나요?”에 답하기 (3차 프로젝트, 8주)',
        '부트캠프 3차 개인 프로젝트 · 8주 · 김승현',
        ['답: 된다 · 아슬아슬 · 안 된다 · 모르겠다', 'AI는 읽기만, 판단은 계산 프로그램', '좋은 결과와 나쁜 결과를 모두'])

# ================================================================ 2 상황
s = new(2, 'TITLE_AND_BODY', '“이 믹서로 이걸 할 수 있나?”', '상황')
card(s, 0.6, 1.35, 3.0, 2.45, [P('공연 엔지니어의 질문', 10.5, True, RED),
     P('“이 믹서로 무대 모니터 10곳에 따로 소리를 보낼 수 있나?”', 13, True, DARK, sb=8, line=1.15),
     P('“볼륨을 내려도 무대 모니터 소리는 그대로인가?”', 13, True, DARK, sb=10, line=1.15)], name='Questions')
for i, yy in enumerate((1.6, 2.45, 3.3)):
    box(s, 3.95, yy - 0.2, 0.4, 0.4, WHITE, RED, shape=MSO_SHAPE.OVAL, name='Mic %d' % (i + 1), lw=2)
    line(s, 4.35, yy, 5.2, 2.45, MUTED, 1.5, name='Mic line %d' % (i + 1))
text(s, 3.7, 3.6, 0.9, 0.3, [P('마이크', 10.5, True, DARK, align=C)], name='Mic label')
card(s, 5.2, 1.75, 1.6, 1.4, [P('믹서', 15, True, WHITE, align=C), P('모아서 섞고', 10.5, False, WHITE, align=C, sb=4),
     P('나눠 보냄', 10.5, False, WHITE, align=C)], fill=DARK, line=None, anchor=M, name='Mixer')
for i, (t, yy) in enumerate((('스피커', 1.6), ('무대 모니터', 2.45), ('녹음', 3.3))):
    line(s, 6.8, 2.45, 7.55, yy, MUTED, 1.5, name='Out line %d' % (i + 1))
    card(s, 7.55, yy - 0.25, 1.8, 0.5, [P(t, 11.5, True, DARK, align=C)], fill=GREY, line=None, anchor=M,
         m=0.05, name='Out %d' % (i + 1))
band(s, 4.15, '답은 설명서에 있다. 그런데 설명서는 두껍고, 답은 표와 그림에 흩어져 있다.', name='Point')

# ================================================================ 3 노선도
s = new(3, 'CUSTOM_10', '그림은 소리가 지나가는 노선도다', '그림이 중요한 이유')
text(s, 0.6, 1.3, 8.75, 0.35, [R(('신호 흐름도', 13, True, RED), (' = 소리가 지나가는 지하철 노선도', 13, True, DARK))],
     name='Lead')
route_map(s, 0.6, 2.35, [1.3, 3.3, 5.6, 7.9], ['마이크', '음색 조절', '볼륨', '스피커'], 4.45, '무대 모니터',
          branch_dy=1.0, size=12, d=0.34, lw=8, mark=('갈림길: 볼륨 앞', 11), reach=0.7, label_below=True)
card(s, 6.6, 3.15, 2.75, 1.45, [P('질문', 10, True, RED), P('볼륨을 내려도 무대 모니터 소리는 그대로?', 12, True, DARK, sb=2, line=1.1),
     R(('그렇다. ', 12, True, GREEN), ('갈림길이 볼륨 앞이라서', 11, False, DARK), sb=4)], fill=WHITE, name='Question')
foot(s, '설명을 위해 직접 그린 단순한 그림입니다. 이런 답은 표에는 없고 그림에만 있습니다.', y=4.85, w=5.8, h=0.35)

# ================================================================ 4 위험한 오답
s = new(4, 'TITLE_AND_TWO_COLUMNS', '가장 무서운 실수는 안 되는데 “된다”', '가장 무서운 실수')
card(s, 0.6, 1.35, 4.25, 2.1, [P('위험한 오답', 11, True, RED), P('안 되는데 “된다”', 22, True, DARK, sb=6),
     P('믿고 공연 당일에 해 보면 안 된다 → 사고', 12, False, DARK, sb=8, line=1.15)], fill=REDTINT, line=None,
     m=0.2, name='Danger')
card(s, 5.1, 1.35, 4.25, 2.1, [P('괜찮은 답', 11, True, GREEN), P('“모르겠다”', 22, True, DARK, sb=6),
     P('사람이 다시 확인하면 된다 → 사고는 없음', 12, False, DARK, sb=8, line=1.15),
     P('점수에서는 틀린 것으로 센다', 10, False, MUTED, sb=4)], fill=GREY, line=None, m=0.2, name='Unknown')
text(s, 0.6, 3.65, 8.75, 0.35, [P('답은 네 가지: 된다 · 아슬아슬(여유가 10% 미만) · 안 된다 · 모르겠다', 12, False, DARK)],
     name='Answers')
band(s, 4.15, '그래서 점수와 따로, 위험한 오답이 몇 개인지를 셌다.', fill=REDTINT, name='Point')

# ================================================================ 5 모의고사
s = new(5, 'CUSTOM_5', '정답이 확실한 모의고사를 직접 만들었다', '채점 방법')
for i, (big, head, small) in enumerate([('3곳', '가상의 회사 설명서', '이름과 수치를 바꿔 직접 만듦. 장비 24개'),
                                        ('300문제', '연습 시험', '표를 보는 문제, 그림을 보는 문제, 둘 다 보는 문제'),
                                        ('계산', '정답은 프로그램이', '규칙대로 계산하므로 채점에 사람 실수가 없음')]):
    stat(s, 0.6 + i * 3.0, 1.35, 2.75, 1.85, big, head, small, name='Make %d' % (i + 1))
card(s, 0.6, 3.4, 4.25, 1.2, [P('비교 기준 1 · 동전 던지기', 10.5, True, RED), P('그림 문제 50점', 18, True, DARK, sb=2),
     P('답이 “된다 / 안 된다” 둘뿐이라', 10, False, MUTED, sb=2)], fill=GREY, line=None, m=0.14, name='Coin')
card(s, 5.1, 3.4, 4.25, 1.2, [P('비교 기준 2 · 늘 같은 답만 찍기', 10.5, True, RED), P('전체 37점', 18, True, DARK, sb=2),
     P('늘 “된다”만 답해도 37.0%를 맞힘', 10, False, MUTED, sb=2)], fill=GREY, line=None, m=0.14, name='Mode')

# ================================================================ 6 공정한 시험
s = new(6, 'CUSTOM_5', '시험지는 봉인하고, 합격선은 먼저 공개했다', '공정한 시험')
steps = [('1. 시험지 봉인', '2주차. 새 회사의 시험지 두 개를 만들자마자 잠금'),
         ('2. 합격선 공개', '7주차. 시험 전에 합격 기준 네 가지를 문서로'),
         ('3. 프로그램 고정', '합격선을 정한 뒤로 고치지 않게 잠금'),
         ('4. 딱 한 번 시험', '봉인이 그대로인지 확인하고 한 번만 풂')]
for i, (h, p) in enumerate(steps):
    x = 0.6 + i * 2.25
    card(s, x, 1.4, 2.0, 1.9, [P(h, 13, True, DARK, line=1.1), P(p, 10.5, False, MUTED, sb=6, line=1.15)],
         fill=(REDTINT if i == 3 else WHITE), line=(None if i == 3 else LINE), name='Step %d' % (i + 1))
    if i < 3:
        arrow(s, x + 2.0 + 0.085, 2.25, 'Step arrow %d' % (i + 1))
text(s, 0.6, 3.5, 8.75, 0.4, [R(('모의고사', 13, True, DARK), (' = 연습 시험     ', 13, False, DARK),
     ('수능', 13, True, RED), (' = 처음 보는 시험지', 13, False, DARK))], name='Analogy')
band(s, 4.15, '결과를 보고 기준을 바꾸지 않는다.', name='Point')

# ================================================================ 7 방법 A
s = new(7, 'TITLE_AND_BODY', '시도 1: AI에게 다 맡기면 찍기보다 못했다', '시도 1 · 방법 A “AI가 읽고 판단”')
bars(s, 0.6, 1.5, 5.6, [('늘 같은 답만 찍기', 37.0, '37.0%', 'B0B0B0'), ('방법 A: AI가 읽고 판단', 28.3, '28.3%', RED)],
     bar_h=0.5, gap=0.3, prefix='Score')
card(s, 6.45, 1.35, 2.9, 2.3, [P('왜 틀렸나', 10.5, True, RED), P('숫자는 맞게 읽었다', 13, True, DARK, sb=6),
     P('비교하고 규칙을 적용하는 데서 틀렸다', 13, True, RED, sb=4, line=1.1),
     P('표 문제 오답 4개 중 3개 (85개 중 63개, 74%)', 9.5, False, MUTED, sb=8, line=1.15)], name='Why')
band(s, 3.95, '읽기와 판단을 한 AI에게 다 맡기면, 판단에서 무너진다.', name='Point')
foot(s, '연습 시험 300문제, 100점 만점으로 환산.', y=4.7, h=0.3)

# ================================================================ 8 방법 B
s = new(8, 'TITLE_AND_BODY', '개선 1: 판단을 계산 프로그램에 맡기자 77점', '개선 1 · 방법 B “AI는 읽기만, 판단은 계산 프로그램”')
card(s, 0.6, 1.3, 2.4, 0.5, [P('AI: 숫자만 읽어 옴', 12, True, DARK, align=C)], fill=GREY, line=None, anchor=M, m=0.05,
     name='Role AI')
arrow(s, 3.12, 1.49, 'Role arrow')
card(s, 3.35, 1.3, 2.85, 0.5, [P('계산 프로그램: 비교·판단', 12, True, WHITE, align=C)], fill=DARK, line=None, anchor=M,
     m=0.05, name='Role calc')
bars(s, 0.6, 2.1, 5.6, [('늘 같은 답만 찍기', 37.0, '37.0%', 'B0B0B0'), ('방법 A', 28.3, '28.3%', 'E9A3A1'),
                        ('방법 B', 77.0, '77.0%', RED)], bar_h=0.42, gap=0.2, prefix='Score')
stat(s, 6.45, 1.3, 2.9, 1.5, '+49점', '28점 → 77점', '28.3% → 77.0%, +48.7%p', name='Gain')
stat(s, 6.45, 2.95, 2.9, 1.5, '62 → 20개', '위험한 오답', '연습 시험 300문제 기준', name='Danger')
foot(s, '주의: 방법 B의 그림 문제 54점(54.4%)은 그림을 못 보고 찍은 결과라 개선으로 세지 않는다.', y=4.75, w=5.6, h=0.4)

# ================================================================ 9 방법 C
s = new(9, 'CUSTOM_10', '개선 2: 그림은 노선도처럼 받아 적게 했다', '개선 2 · 방법 C “받아 적고, 프로그램이 길을 따라감”')
route_map(s, 0.6, 1.75, [0.85, 1.75, 2.65, 3.55], ['마이크', '음색 조절', '볼륨', '스피커'], 2.2, '모니터',
          branch_dy=0.85, size=9, d=0.22, lw=5, label_w=0.9, prefix='Mini')
arrow(s, 3.95, 2.0, 'Arrow 1')
card(s, 4.15, 1.35, 2.45, 1.75, [P('AI가 받아 적은 것', 10.5, True, RED),
     P('정류장: 마이크 → 음색 조절 → 볼륨 → 스피커', 11, True, DARK, sb=4, line=1.15),
     R(('갈림길: ', 11, True, DARK), ('모니터는 볼륨 앞', 11, True, BRANCH), sb=6)], fill=GREY, line=None, name='Written')
arrow(s, 6.68, 2.0, 'Arrow 2')
card(s, 6.9, 1.35, 2.45, 1.75, [P('프로그램이 길을 따라감', 10.5, True, RED),
     P('볼륨을 내려도 모니터는?', 11, True, DARK, sb=4, line=1.15),
     P('볼륨 앞에서 갈라짐 → 그대로', 11, False, DARK, sb=4, line=1.15)], fill=BLUE, line=None, name='Follow')
stat(s, 0.6, 3.3, 2.75, 1.45, '91점', '연습 시험 그림 문제', '91.1% (전체 90점, 90.3%)', name='Score fig')
card(s, 3.55, 3.3, 5.8, 1.45, [P('그림을 보고 바로 판단시켜 봤더니 찍기 수준', 13, True, DARK, line=1.1),
     P('그림 문제 49~57점(48.9~56.7%). 판단은 빼고 받아 적게만 하니 91점.', 10.5, False, MUTED, sb=6, line=1.15)],
     fill=GREY, line=None, anchor=M, m=0.18, name='Direct')

# ================================================================ 10 실전 1
s = new(10, 'TITLE_AND_BODY', '실전 1: 83점, 그래도 불합격', '실전 1 · 처음 보는 시험지 (새 회사, 같은 그림 스타일)')
band(s, 1.3, '불합격 — 합격 기준 4개 중 3개 통과', size=14, fill=REDTINT, h=0.5, name='Verdict', m=0.08)
rows = [['기준', '합격선', '결과', '통과'],
        ['전체 점수', '75/92 이상', '76 (83점)', '통과'],
        ['그림 문제 점수', '23/30 이상', '23 (77점)', '통과 (아슬아슬)'],
        ['그림 문제 위험한 오답', '2개 이하', [('5개', 'red')], [('미달', 'red')]],
        ['표 문제 위험한 오답', '4개 이하', '2개', '통과']]
table(s, 0.6, 1.95, [2.0, 1.15, 1.1, 1.35], rows, size=10.5, row_h=0.4, name='Pass table',
      col_align=[C, C, C, C], hl_rows=(3,))
stat(s, 6.45, 1.95, 2.9, 1.42, '50 → 77점', '그림 문제: 방법 B → 방법 C', '50.0% → 76.7%. 효과는 있었다',
     name='Fig gain')
stat(s, 6.45, 3.45, 2.9, 1.4, '5개', '그림 문제 위험한 오답', '기준 2개 이하. 그림을 잘못 읽음', name='Fig danger')
foot(s, '처음 보는 시험지 92문제. 전체 82.6%. 위험한 오답은 전체 7개, 그중 그림 문제 5개.', y=4.1, w=5.6, h=0.4)

# ================================================================ 11 실전 2
s = new(11, 'TITLE_AND_TWO_COLUMNS', '실전 2: 그림이 있는 쪽을 찾지 못했다', '실전 2 · 처음 보는 그림 스타일')
for i, (t, sub) in enumerate([('1. 찾기', '그림이 있는 쪽'), ('2. 읽기', '노선도 받아 적기'), ('3. 판단', '프로그램이 계산')]):
    x = 0.6 + i * 1.95
    card(s, x, 1.4, 1.7, 1.0, [P(t, 14, True, WHITE if i == 0 else DARK, align=C),
         P(sub, 10, False, WHITE if i == 0 else MUTED, align=C, sb=2)], fill=(RED if i == 0 else GREY), line=None,
         anchor=M, m=0.08, name='Stage %d' % (i + 1))
    if i < 2:
        arrow(s, x + 1.78, 1.84, 'Stage arrow %d' % (i + 1), color=MUTED)
text(s, 0.6, 2.5, 5.6, 0.35, [P('여기서 막힘: 30문제 모두 그림 쪽을 못 찾음', 12, True, RED)], name='Stuck')
stat(s, 6.6, 1.35, 2.75, 1.55, '0 / 30', '그림 문제 정답 (방법 C)', '0.0%. 모두 “모르겠다”', name='Zero')
band(s, 3.25, '도서관에서 책을 못 찾으면, 읽을 수도 없다.', name='Library')
foot(s, '위험한 오답 0개는 답을 안 해서이지, 안전해진 것이 아니다. 그림을 못 보는 방법 B는 50점(50.0%), 동전 수준.',
     y=4.05, w=5.8, h=0.45)

# ================================================================ 12 실전 3
s = new(12, 'CUSTOM_10', '실전 3: 진짜 설명서에서는 동전 던지기 수준', '실전 3 · 진짜 설명서 33문제')
bars(s, 0.6, 1.4, 5.7, [('늘 “된다”만 찍기', 69.7, '69.7%', 'B0B0B0'), ('동전 던지기', 50.0, '우연', 'B0B0B0'),
                        ('방법 B', 51.5, '51.5%', RED), ('방법 C', 0.0, '0.0%', RED)],
     bar_h=0.4, gap=0.2, prefix='Score')
card(s, 6.55, 1.35, 2.8, 1.65, [P('방법 C는 왜 0점?', 10.5, True, RED),
     P('진짜 설명서 그림은 사진 파일이 아니라 선으로 그린 형식', 11, True, DARK, sb=4, line=1.15),
     P('그림으로 알아보지도 못해 모두 “모르겠다”', 10, False, MUTED, sb=4, line=1.15)], name='Why zero')
card(s, 6.55, 3.1, 2.8, 1.5, [P('정답은 누가?', 10.5, True, RED),
     P('Claude가 설명서를 대조해 작성, ChatGPT가 따로 풀어 33개 중 31~32개 같음', 10, False, DARK, sb=4, line=1.15),
     P('사람이 확인한 정답은 아님', 10, True, RED, sb=4)], name='Who')
foot(s, '진짜 설명서 6개 제품의 그림 문제 중 정답이 확실한 33개. 방법 B는 “안 된다” 10개 중 9개를 “된다”로 답함. '
     '설명서 그림은 저작권 때문에 싣지 않는다.', y=3.95, w=5.7, h=0.6)

# ================================================================ 13 한 장 요약
s = new(13, 'CUSTOM_4_1', '연습에서 크게 좋아졌지만, 실전에서는 사라졌다', '한 장 요약 · 그림 문제 점수')
picture(s, os.path.join(FIG, 'easy_generalization.png'), 0.6, 1.3, 5.6, 'Fig easy generalization')
card(s, 6.75, 1.3, 2.6, 1.25, [P('방법 B', 10.5, True, BRANCH), P('어디서나 50점 근처', 13, True, DARK, sb=3),
     P('그림을 못 보니 동전 수준', 10, False, MUTED, sb=3)], m=0.12, name='Side B')
card(s, 6.75, 2.65, 2.6, 1.25, [P('방법 C', 10.5, True, 'F47230'), P('91 → 77 → 0 → 0', 13, True, DARK, sb=3),
     P('처음 보는 것일수록 떨어짐', 10, False, MUTED, sb=3)], m=0.12, name='Side C')
card(s, 0.6, 4.1, 8.75, 1.1, [P('판단을 계산 프로그램에 맡겨 점수를 크게 올렸고, 그림을 노선도처럼 받아 적게 해 그림 문제도 찍기 수준에서 '
     '77점까지 올렸지만, 위험한 실수는 줄지 않았고 처음 보는 형식에서는 그림을 찾는 단계부터 막혔다.', 12, True, DARK, line=1.15)],
     fill=GREY, line=None, anchor=M, m=0.16, name='Summary')

# ================================================================ 14 시연
s = new(14, 'TITLE_AND_TWO_COLUMNS', '시연: 잘 되는 문제와 안 되는 문제', '시연 · 가상 설명서')
demo = [('잘 되는 예', '가상 믹서 CA-M32-1', ('“된다”', '그림을 못 보고 찍음 → 위험한 오답', RED),
         ('“안 된다”', '노선도를 따라가 정답', GREEN)),
        ('안 되는 예', '가상 믹서 CA-M8-3', ('“안 된다”', '찍었는데 우연히 맞음', MUTED),
         ('“된다”', '갈림길을 한 칸 앞으로 잘못 읽음 → 위험한 오답', RED))]
for i, (tag, dev, b, c) in enumerate(demo):
    x = 0.6 + i * 4.5
    paras = [P(tag, 11, True, RED), P(dev, 10, False, MUTED, sb=2),
             P('볼륨을 내려도 모니터 2번 소리는 그대로인가?', 12.5, True, DARK, sb=4, line=1.1),
             R(('정답: ', 11, False, DARK), ('안 된다', 11, True, DARK), (' (갈림길이 볼륨 뒤)', 10, False, MUTED), sb=4)]
    for lab, (ans, why, colr) in (('방법 B', b), ('방법 C', c)):
        paras.append(R((lab + '  ', 11, True, DARK), (ans + '  ', 11, True, colr), sb=8))
        paras.append(P(why, 10, False, colr if colr != MUTED else MUTED, line=1.1))
    card(s, x, 1.35, 4.25, 2.65, paras, fill=(WHITE if i == 0 else REDTINT), line=(LINE if i == 0 else None),
         m=0.18, name='Demo %d' % (i + 1))
foot(s, '화면에는 직접 만든 가상 설명서만 띄운다. 실제 제조사 설명서는 보여 주지 않는다.', y=4.15, w=6.0, h=0.35)

# ================================================================ 15 배운 것
s = new(15, 'TITLE_AND_TWO_COLUMNS', '배운 것: 역할을 나누고, 실전으로 확인한다', '배운 것과 다음 할 일')
lessons = [('1', 'AI에게 다 맡기지 않는다', '읽기는 AI, 판단은 계산 프로그램. 역할을 나누자 28점 → 77점'),
           ('2', '연습 점수 ≠ 실전 점수', '처음 보는 시험지로 꼭 확인한다. 연습 91점이 실전에서는 0점까지'),
           ('3', '나쁜 결과도 그대로', '불합격, 0점, 찍기 수준도 숨기지 않고 보고한다')]
for i, (n, h, p) in enumerate(lessons):
    stat(s, 0.6 + i * 3.0, 1.35, 2.75, 2.1, n, h, p, name='Lesson %d' % (i + 1))
card(s, 0.6, 3.65, 8.75, 1.15, [R(('다음  ', 12, True, RED), ('그림이 있는 쪽을 찾는 단계부터 고친다.', 13, True, DARK)),
     R(('그다음  ', 12, True, RED), ('다음 프로젝트(가짜 목소리 탐지)에 이 채점 방법을 그대로 가져간다.', 13, True, DARK), sb=6)],
     fill=REDTINT, line=None, anchor=M, m=0.2, name='Next')

# ================================================================ 16 감사 / 크레딧 (템플릿 20번 장)
D.thanks(16)
sys.exit(save_and_report(D.finish(), args.out, D.notes, forbidden=FORBIDDEN))
