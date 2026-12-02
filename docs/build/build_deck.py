"""3차 A 발표 자료(pptx, 기술용) 빌드 — 2차 발표와 같은 Slidesgo 템플릿·레이아웃·글꼴(맑은 고딕)·색.

사용:
    .venv/Scripts/python.exe docs/build/build_deck.py [출력.pptx] [--template 템플릿.pptx] [--notes 대본.md]
기본 출력: docs/발표자료_3차A_김승현.pptx, 기본 대본: docs/발표대본_3차A.md
기본 템플릿: ../Project2/docs/Electric Motors Manufacturing Company Profile by Slidesgo.pptx (2차와 같은 파일)

- 공용 부품은 deck_lib.py, 검사는 deck_check.py. 쉬운 설명 덱은 build_deck_easy.py.
- 발표자 노트는 대본 md의 '## N. 제목' 절에서 읽는다(대본 원본은 md 하나).
- 수치는 docs/종합보고_1-8주차.md에서만 옮겼다.
- 실제 매뉴얼의 그림·쪽 이미지는 넣지 않는다(저작권). 그래프는 docs/build/fig/r8_*.png(가상·집계 수치)만.
- 빌드 끝에 글자 넘침 검사와 맑은 고딕에 없는 글자 검사를 하고, 문제가 있으면 종료 코드 1.
"""
import argparse
import os
import sys

from pptx.enum.text import MSO_ANCHOR

from deck_check import save_and_report
from deck_lib import (BLUE, C, DARK, DEFAULT_TMPL, DOCS, FIG, GREY, LINE, MUTED, ORANGE, RED, REDTINT, WHITE,
                      BODY, Deck, L, P, R, arrow, card, foot, picture, pill, table, text)

ap = argparse.ArgumentParser()
ap.add_argument('out', nargs='?', default=os.path.join(DOCS, '발표자료_3차A_김승현.pptx'))
ap.add_argument('--template', default=DEFAULT_TMPL)
ap.add_argument('--notes', default=os.path.join(DOCS, '발표대본_3차A.md'))
args = ap.parse_args()

D = Deck(args.template, args.notes)
new_slide = D.new_slide

# ================================================================ 1 표지
D.cover(['음향 장비 매뉴얼', '멀티모달 RAG'], 30, "표와 블록 다이어그램을 근거로 '이 장비로 이 운용이 되는가'에 답하기",
        '부트캠프 3차 개인 프로젝트 A · 8주 · 김승현',
        ['로컬 qwen2.5:14b · qwen2.5vl:7b · bge-m3', '가능 · 경계 · 불가 · 판정 불가', '모델은 읽기만, 판정은 코드'])

# ================================================================ 2 문제
s = new_slide(2, 'CUSTOM_6', '근거가 표와 그림에 흩어져 있다', '문제')
cw, gap, y0, ch = 2.75, 0.25, 1.4, 2.55
xs = [0.6 + i * (cw + gap) for i in range(3)]
card(s, xs[0], y0, cw, ch, [P('현장의 질문', 10, True, RED),
     P('“이 믹서로 모니터 믹스', 13, True, DARK, sb=8), P('10개를 만들 수 있나?”', 13, True, DARK),
     P('“이 송출은 페이더 앞에서', 13, True, DARK, sb=8), P('갈라지나?”', 13, True, DARK),
     P('공연·방송 현장에서 매뉴얼 근거로 답해야 하는 질문', 10.5, False, MUTED, sb=10, line=1.15)], name='Card 1')
card(s, xs[1], y0, cw, ch, [P('근거가 있는 곳', 10, True, RED),
     R(('값', 13, True, DARK), (' → 표', 13, False, DARK), sb=8),
     P('채널 수, 버스 수, 무선 채널', 10.5, False, MUTED, line=1.15),
     R(('갈라지는 위치', 13, True, DARK), (' → 그림', 13, False, DARK), sb=10),
     P('송출이 어느 블록에서 갈라지는지(탭 위치)는 블록 다이어그램에만 있다', 10.5, False, MUTED, line=1.15)],
     name='Card 2')
card(s, xs[2], y0, cw, ch, [P('답 네 가지', 10, True, RED),
     P('가능 · 경계 · 불가 · 판정 불가', 12.5, True, DARK, sb=8),
     P("경계 = 사양 안이지만 여유 10% 미만. 판정 불가 = 매뉴얼에 사양이 없음", 10.5, False, MUTED, sb=6, line=1.15),
     P('회피(판정 불가로 물러섬)도 정답이 아니면 오답으로 센다', 10.5, False, MUTED, sb=6, line=1.15)],
     name='Card 3')
card(s, 0.6, 4.18, 8.75, 0.62, [R(('치명', 14, True, RED),
     ("  정답이 '불가'인데 '가능'이라고 답한 오답. 현장 사고로 이어지므로 정답률과 따로 센다", 12, True, DARK))],
     fill=REDTINT, line=None, anchor=MSO_ANCHOR.MIDDLE, m=0.18, name='Fatal def')

# ================================================================ 3 평가 설계
s = new_slide(3, 'CUSTOM_5', '정답은 코드가 계산하고, 시험은 미리 봉인했다', '평가 설계')
ev = [('데이터 · 가상 매뉴얼', ['가상 제조사 3곳, 장비 24, 흐름도 24'],
       '흐름도 양식 S1~S3. 사양 값은 표에만, 탭 위치는 그림에만. 정답은 판정 규칙 코드가 계산'),
      ('문항 · 개발 300', ['표 T 150 · 그림 F 90 · 표+그림 TF 60'],
       "F는 가능:불가 50:50. TF 12개는 표만 보면 '가능', 그림 때문에 '불가'"),
      ('기준선', ["'가능'만 답해도 37.0% · 그림 문항 우연 50%"],
       '모든 점수를 이 두 줄과 나란히 읽는다'),
      ('홀드아웃 · 1회', ['H1 새 제조사 · H2 새 제조사 + 새 흐름도 양식'],
       '2주차에 해시로 봉인 → 합격선 등록 → 코드 동결(freeze-w7) → 봉인 대조 5/5 → 한 번만 실행')]
for i, (tag, hs, p) in enumerate(ev):
    x = 0.6 + (i % 2) * 4.45; y = 1.35 + (i // 2) * 1.88
    paras = [P(tag, 10, True, RED)] + [P(h, 12.5, True, DARK, sb=4, line=1.1) for h in hs] + \
            [P(p, 10.5, False, MUTED, sb=6, line=1.15)]
    card(s, x, y, 4.3, 1.75, paras, m=0.14, name='Card %d' % (i + 1))

# ================================================================ 4 구성
s = new_slide(4, 'CUSTOM_10', '다섯 가지 구성을 같은 문항으로 비교했다', '비교한 구성')
y0, bh = 1.35, 0.95
nodes = [('질문', '장비 + 조건', 0.6, 0.95, GREY),
         ('검색', 'BM25 + 벡터, 상위 3쪽', 1.8, 1.45, GREY)]
for t, sub, x, w, f in nodes:
    card(s, x, y0 + 0.5, w, bh, [P(t, 11.5, True, DARK), P(sub, 9.5, False, BODY, sb=3, line=1.1)],
         fill=f, line=None, m=0.1, anchor=MSO_ANCHOR.MIDDLE, name='Node ' + t)
arrow(s, 1.6, y0 + 0.92, 'Arrow 1')
arrow(s, 3.3, y0 + 0.92, 'Arrow 2')
card(s, 3.5, y0, 2.2, bh, [P('②c 값 추출 (LLM)', 11, True, DARK),
     P('{장비명, 값, 쪽}만 JSON으로', 9.5, False, BODY, sb=3, line=1.1)], fill=ORANGE, line=None, m=0.1,
     anchor=MSO_ANCHOR.MIDDLE, name='Node c2c')
card(s, 3.5, y0 + bh + 0.1, 2.2, bh, [P('⑤ 그래프 추출 (비전)', 11, True, DARK),
     P('색인 때 1회. 본선 순서·탭 위치. 질문은 안 봄', 9.5, False, BODY, sb=3, line=1.1)], fill=ORANGE, line=None,
     m=0.1, anchor=MSO_ANCHOR.MIDDLE, name='Node c5')
arrow(s, 5.8, y0 + 0.92, 'Arrow 3')
card(s, 6.0, y0 + 0.5, 1.6, bh, [P('코드 판정', 11.5, True, DARK), P('정답 생성과 같은 규칙', 9.5, False, BODY, sb=3, line=1.1)],
     fill=BLUE, line=None, m=0.1, anchor=MSO_ANCHOR.MIDDLE, name='Node judge')
arrow(s, 7.7, y0 + 0.92, 'Arrow 4')
card(s, 7.9, y0 + 0.5, 1.45, bh, [P('위험도 채점', 11.5, True, DARK), P('정답·치명·회피', 9.5, False, BODY, sb=3, line=1.1)],
     fill=BLUE, line=None, m=0.1, anchor=MSO_ANCHOR.MIDDLE, name='Node risk')
rows = [['구성', '입력', '판정', '구성', '입력', '판정'],
        ['① 검색 없음', '-', 'LLM', '③c 캡션', '글 + 그림 설명문', '코드'],
        ['② 글 RAG', '글', 'LLM', '④c 그림 직접', '글 + 그림 이미지', '코드 (조건은 비전)'],
        ['②c 글 RAG', '글', [('코드', True)], '⑤ 구조 추출', '글 + 그림 그래프', [('코드', True)]]]
table(s, 0.6, 3.5, [1.35, 0.75, 0.8, 1.4, 2.2, 2.25], rows, size=10, row_h=0.31, name='Config table',
      bold_first_col=True)
legend = [('회색 = 입력·검색', GREY, 1.5), ('주황 = 모델이 읽기', ORANGE, 1.6), ('파랑 = 코드 (같은 입력이면 같은 답)', BLUE, 2.9)]
x = 0.6
for t, f, w in legend:
    pill(s, x, 4.9, w, 0.3, t, fill=f, size=9.5, align=C, name='Legend')
    x += w + 0.15

# ================================================================ 5 개선 ① 판정 코드화
s = new_slide(5, 'TITLE_AND_BODY', '판정을 코드로 옮기자 +48.7%p', '개선 ① · 개발 300문항')
cw, gap = 2.75, 0.25
st = [('28.3 → 77.0%', '② 모델 판정 → ②c 코드 판정', "②는 '가능'만 답하는 기준선 37.0%보다 낮았다. 검색과 발췌는 같고 판정만 바꿨다"),
      ('62 → 20', '치명 건수', '반복 실행에서 라벨이 바뀐 문항도 ② 23개 → ②c 1개'),
      ('74%', '② 표 문항 오답 85건 중 63건', '값은 맞게 읽고 10% 여유 규칙을 잘못 적용. 모델이 경계를 애매할 때 쓰는 답처럼 썼다')]
for i, (n, h, p) in enumerate(st):
    x = 0.6 + i * (cw + gap)
    card(s, x, 1.35, cw, 2.35, [P(n, 24, True, RED), P(h, 12, True, DARK, sb=6, line=1.1),
         P(p, 10.5, False, MUTED, sb=6, line=1.15)], name='Stat %d' % (i + 1))
card(s, 0.6, 3.85, 5.6, 1.08, [P('주의: 그림 문항(F) 54.4%는 개선이 아니다', 12, True, DARK),
     P('글만 보는 ②c는 흐름도를 볼 수 없다. 회피가 추측으로 바뀌어 우연 50% 근처가 된 것', 10.5, False, MUTED, sb=4, line=1.15)],
     fill=GREY, line=None, m=0.16, anchor=MSO_ANCHOR.MIDDLE, name='Caveat')
foot(s, '판정 코드는 정답 값을 넣으면 300문항 정답을 모두 재현한다(테스트) → ②c 이후의 오답은 모두 읽기 오류.',
     x=0.6, y=4.98, w=5.6)

# ================================================================ 6 개선 ② 구조 추출
s = new_slide(6, 'CUSTOM_4_1', '그림은 판단이 아니라 구조로 읽게 했다', '개선 ② · 개발 300문항')
picture(s, os.path.join(FIG, 'r8_steps.png'), 0.6, 1.35, 5.45, 'Fig steps')
cx, cwid = 6.3, 3.05
side = [('④c 그림 직접 판단', 'F 48.9 / 56.7%', '비전 모델이 그림을 보고 조건을 판단 → 우연 수준', GREY),
        ('⑤ 구조 추출 (그림 확대)', '전체 90.3% · F 91.1%', '그래프 JSON만 뽑고 판정은 코드. TF 85.0%, 치명 13', REDTINT),
        ('같은 ⑤, 쪽 전체 입력', '전체 72.0%', '한 쪽의 흐름도 둘 중 하나를 자주 빠뜨림(회피 24.8%)', GREY)]
for i, (tag, h, p, f) in enumerate(side):
    card(s, cx, 1.35 + i * 1.08, cwid, 1.0, [P(tag, 9.5, True, RED), P(h, 12, True, DARK, sb=1),
         P(p, 9.5, False, MUTED, sb=1, line=1.1)], fill=f, line=None, m=0.08, anchor=MSO_ANCHOR.MIDDLE,
         name='Side %d' % (i + 1))
text(s, 0.6, 4.62, 8.75, 0.58, [P('같은 비전 모델이라도 판단을 시키면 우연, 구조만 뽑게 하면 91%. ② → ②c와 같은 생각을 그림에 적용했다.',
     12.5, True, DARK, line=1.15)], anchor=MSO_ANCHOR.MIDDLE, name='Quote')

# ================================================================ 7 남은 위험
s = new_slide(7, 'MAIN_POINT', '정답률이 올라도 치명은 남았다', '남은 위험 · 개발 300문항')
cw, gap = 2.75, 0.25
rk = [('13', '⑤의 개발 치명', '10건이 표 문항: 무선 장비 값 지어냄 7, 경로표 읽기 3. 그림 읽기 실패는 3건'),
      ('57.8%', '⑤ 그래프의 탭 위치 정확도', '그림 문항 점수는 91.1%. 한 블록 어긋남이 문항 답을 거의 안 바꿔 오류가 가려졌다'),
      ('20 → 42', '③c 그림 캡션의 치명', '전체 정답률은 77.0 → 76.0으로 비슷한데 위험은 두 배. 추측 방향만 바뀌었다')]
for i, (n, h, p) in enumerate(rk):
    x = 0.6 + i * (cw + gap)
    card(s, x, 1.35, cw, 2.4, [P(n, 26, True, RED), P(h, 12, True, DARK, sb=6, line=1.1),
         P(p, 10.5, False, MUTED, sb=6, line=1.15)], name='Risk %d' % (i + 1))
text(s, 0.6, 3.95, 4.6, 1.0, [P('지어냄을 잡는 규칙(근거 쪽에 장비 이름이 있나)은 개발 오답을 보고 만든 것이라 지표로만 두었다.',
     12, True, DARK, line=1.2)], anchor=MSO_ANCHOR.MIDDLE, name='Quote')

# ================================================================ 8 합격선 등록
s = new_slide(8, 'CUSTOM_10', '합격선은 홀드아웃을 열기 전에 고정했다', '사전 등록 · 7주차')
rows = [['#', '기준 (강사 피드백 반영)', '등록 (100문항 기준)', 'H1 환산 (92문항, 부록 A)'],
        ['1', '전체 정답', '81/100 이상 (개발 90.3 - 10%p)', [('75/92 이상', True)]],
        ['2', '그림 문항 F 정답', '23/30 이상 (②c 54.4 + 20%p)', '23/30 그대로'],
        ['3', '그림 문항(F·TF) 치명', '2건 이하', '2건 이하 그대로'],
        ['4', '표 문항(T) 치명', '5건 이하', [('4건 이하 (T 42문항)', True)]]]
table(s, 0.6, 1.35, [0.35, 2.3, 3.05, 3.05], rows, size=10.5, row_h=0.36, name='Prereg table',
      col_align=[C, L, L, L])
card(s, 0.6, 3.27, 8.75, 0.55, [P('생성기가 H1 문항을 92개만 만들어(DSP 경로 여부형 0개), 실행 전·결과 보기 전에 엄한 쪽으로 비율 환산했다. '
     '전체 치명은 첫 줄에 함께 적는다. H2는 판정 없이 기록만.', 10, False, MUTED, line=1.2)], fill=WHITE, line=None, m=0,
     name='Note')
rows = [['반복 측정', '정답률 1회 → 2회', '라벨 바뀐 문항'],
        ['② 모델 판정', '28.3 → 28.0', '23'],
        ['②c 코드 판정', '77.0 → 76.7', '1'],
        ['⑤ 그래프 (확대)', '90.3 → 90.3', [('0', 'red')]]]
table(s, 0.6, 3.95, [1.6, 1.6, 1.3], rows, size=10, row_h=0.28, name='Repeat table', bold_first_col=True,
      col_align=[L, C, C])
card(s, 5.4, 3.95, 3.95, 1.2, [P('등록 b40ea64 → 동결 태그 freeze-w7 → 봉인 해시 대조 5/5 → 홀드아웃 1회',
     11, True, DARK, line=1.2), P('temperature 0이라 반복은 GPU 흔들림만 잰다. 불확실성은 문항 수가 더 크게 만든다(F 30문항 ±10%p).',
     9.5, False, MUTED, sb=4, line=1.15)], fill=GREY, line=None, m=0.1, anchor=MSO_ANCHOR.MIDDLE,
     name='Freeze note')

# ================================================================ 9 H1
s = new_slide(9, 'TITLE_AND_BODY', 'H1 불합격: 기준 3/4, 그림 문항 치명 5건', '홀드아웃 H1 · 처음 보는 제조사 · 1회')
card(s, 0.6, 1.3, 8.75, 0.5, [P('H1 불합격 — 기준 3/4 충족, 전체 치명 7건 (T 2 · F 3 · TF 2)', 13, True, 'B23A36')],
     fill=REDTINT, line=RED, anchor=MSO_ANCHOR.MIDDLE, m=0.1, name='Verdict')
rows = [['#', '기준', '합격선', '결과 (⑤ 그래프)', '통과'],
        ['1', '전체 정답', '75/92 이상', '76 (82.6%)', '예'],
        ['2', '그림 문항 F 정답', '23/30 이상', '23 (76.7%)', '예 (경계)'],
        ['3', '그림 문항 치명', '2건 이하', [('5', 'red')], [('아니오', 'red')]],
        ['4', '표 문항 치명', '4건 이하', '2', '예']]
table(s, 0.6, 1.95, [0.35, 1.55, 1.15, 1.45, 1.0], rows, size=10.5, row_h=0.37, name='H1 table',
      col_align=[C, L, C, C, C], hl_rows=(3,))
cx, cwid = 6.4, 2.95
card(s, cx, 1.95, cwid, 1.3, [P('그림 문항 F 정답률', 10, True, RED), P('50.0 → 76.7%', 20, True, DARK, sb=2),
     P('②c(우연) → ⑤. 그림을 읽은 효과는 새 제조사에서도 있었다', 9.5, False, MUTED, sb=2, line=1.1)],
     m=0.12, name='H1 good')
card(s, cx, 3.35, cwid, 1.3, [P('그림 문항 치명', 10, True, RED), P('4 → 5건', 20, True, DARK, sb=2),
     P('②c는 추측해서, ⑤는 그림(탭 위치)을 잘못 읽어서 틀렸다', 9.5, False, MUTED, sb=2, line=1.1)],
     m=0.12, name='H1 bad')
foot(s, 'H1 전체 하락 7.7%p(개발 90.3 → 82.6). 표 문항은 92.9%로 그대로, 그림 문항이 14~15%p 떨어졌다. '
     'H1 탭 위치 정확도 51.9%. DSP 경로 문항은 H1에 없어 재지 못했다.', y=4.0, w=5.6, h=0.65)

# ================================================================ 10 H2
s = new_slide(10, 'TITLE_AND_TWO_COLUMNS', '처음 보는 양식에서는 검색 단계에서 막혔다', '홀드아웃 H2 · 새 흐름도 양식 · 판정 없이 기록')
rows = [['구성 (97문항)', '전체', 'T', 'F (우연 50)', 'TF', '회피율', '치명'],
        ['②c 글만', '68.0', '80.0', '50.0', '64.7', '2.2', '11'],
        ['⑤ 그래프', '43.3', '80.0', [('0.0', 'red')], '11.8', '52.2', '5 (그림 0)']]
table(s, 0.6, 1.35, [1.75, 1.0, 1.0, 1.4, 1.0, 1.1, 1.5], rows, size=11, row_h=0.4, name='H2 table',
      bold_first_col=True, col_align=[L, C, C, C, C, C, C])
cw, gap = 2.75, 0.25
h2 = [('30/30', 'F 문항 모두 흐름도 쪽이 검색 상위 3쪽에 없음', '그래프를 쓸 수 없어 판정 불가로 물러섰다. 글자 없는 그림 쪽은 글 검색으로 못 찾는다(3주차에 적은 한계)'),
      ('6/8', '흐름도 추출도 약해짐', '8개 중 6개만 찾음, 탭 위치 정확도 38.5% (개발 57.8%)'),
      ('0 ≠ 안전', '그림 문항 치명 0', '답을 안 했기 때문이다. 개발 대비 ⑤ 전체 -47.0%p')]
for i, (n, h, p) in enumerate(h2):
    x = 0.6 + i * (cw + gap)
    card(s, x, 2.75, cw, 2.15, [P(n, 22, True, RED), P(h, 11.5, True, DARK, sb=4, line=1.1),
         P(p, 10, False, MUTED, sb=5, line=1.15)], name='H2 card %d' % (i + 1))

# ================================================================ 11 현실 확인
s = new_slide(11, 'CUSTOM_10', '실제 매뉴얼에서는 우연 수준, ⑤는 0%', '현실 확인 · 실제 매뉴얼 33문항 · 참고 측정')
rows = [['구성', '정답률', '95% 구간', '회피율', '치명'],
        ['우연', '50%', '', '', ''],
        ["최빈 기준선 (항상 '가능')", '69.7%', '', '0%', '10'],
        ['②c 글만', [('51.5%', 'red')], '35.2~67.5', '0%', '9'],
        ['⑤ A 동결 그대로 (공식)', [('0.0%', 'red')], '0.0~10.4', '100%', '0'],
        ['⑤ B 벡터 그림 어댑터 (사후 변형)', '0.0%', '0.0~10.4', '100%', '0']]
table(s, 0.6, 1.35, [2.75, 0.85, 1.05, 0.75, 0.6], rows, size=10, row_h=0.33, name='Real table',
      bold_first_col=True, col_align=[L, C, C, C, C])
foot(s, '⑤ A: 그림 찾기가 래스터만 잡아 실제 벡터 다이어그램과 맞는 그래프 0개. B: 벡터 그림을 잘라 넣었지만 '
     '가상 흐름도용 프롬프트가 실제 시스템 다이어그램을 다루지 못해 연결된 그래프 0개(프롬프트는 고치지 않음). '
     '정답 그림 쪽 검색 20/33.', x=0.6, y=3.45, w=6.0, h=0.75)
foot(s, '세트: Behringer X32·XR18·FLOW 8, Midas M32, Allen & Heath SQ-5·Qu-16의 블록 다이어그램 문항 41개 중 확실한 33개'
     '(가능 23 · 불가 10). 매뉴얼 그림은 저작권 때문에 싣지 않는다.', x=0.6, y=4.3, w=4.9, h=0.75)
card(s, 6.75, 1.35, 2.6, 3.0, [P('라벨은 사람이 아니라 Claude', 10, True, RED),
     P('ChatGPT 블라인드 교차', 12, True, DARK, sb=6),
     P('제품별 31/33 (κ 0.86)', 11, False, DARK, sb=4), P('한 번에 32/33 (κ 0.93)', 11, False, DARK),
     P('도구 라벨로 재채점해도 ②c 45.5~48.5%. 결론 같음', 9.5, False, MUTED, sb=6, line=1.15),
     P('모델 간 일치 = 정답 검증 아님', 10.5, True, 'B23A36', sb=6, line=1.1)],
     m=0.14, name='Label check')

# ================================================================ 12 한눈에
s = new_slide(12, 'CUSTOM_4_1', '그림 효과는 낯선 세트에서 사라졌다', '한눈에 · 그림 문항 정답률')
picture(s, os.path.join(FIG, 'r8_generalization.png'), 0.6, 1.3, 5.5, 'Fig generalization')
cx, cwid = 6.35, 3.0
card(s, cx, 1.3, cwid, 1.3, [P('②c 글만', 10, True, RED), P('54.4 · 50.0 · 50.0 · 51.5', 13, True, DARK, sb=3),
     P('어느 세트에서나 우연 50% 근처', 9.5, False, MUTED, sb=3)], m=0.12, name='Side c2c')
card(s, cx, 2.7, cwid, 1.3, [P('⑤ 구조 추출', 10, True, RED), P('91.1 → 76.7 → 0 → 0', 13, True, DARK, sb=3),
     P('개발 · H1 · H2(검색 막힘) · 실제(그림 못 봄)', 9.5, False, MUTED, sb=3, line=1.1)], m=0.12, name='Side c5')
card(s, 0.6, 4.25, 8.75, 0.95, [P('“판정을 코드로 옮겨 +48.7%p, 그림 구조 추출은 그림 문항 정답률을 우연 수준에서 77%로 올렸지만, '
     '치명을 줄이지는 못했고, 처음 보는 양식에서는 검색 단계에서 막혔다.”', 13, True, DARK, line=1.15)],
     fill=GREY, line=None, anchor=MSO_ANCHOR.MIDDLE, m=0.16, name='Central sentence')

# ================================================================ 13 시연
s = new_slide(13, 'CUSTOM_5', '시연: 좋은 예와 나쁜 예 여섯 문항', '시연 · Streamlit 데모')
rows = [['#', '장면', '보여 줄 것'],
        ['1', '표 문항, 둘 다 맞음', 'AUX 11개 / 사양 12개 → 여유 8.3% < 10% → 경계. 10% 규칙을 코드가 계산'],
        ['2', '그림 문항, ②c 치명 → ⑤ 정답', "②c는 탭 위치를 추측해 '가능'(치명), ⑤는 그래프에서 '불가'"],
        ['3', '표+그림, 그림 때문에 불가', '표만 보면 가능(입력 13/24), 흐름도 조건이 불가를 정함'],
        ['4', '판정 불가가 정답', "FX 랙 사양이 매뉴얼에 없음 → 둘 다 '판정 불가'로 맞힘"],
        ['5', '⑤가 치명을 낸 그림 문항', "탭 위치를 한 블록 잘못 읽어 '가능'. ②c는 추측이 우연히 맞음"],
        ['6', '둘 다 치명 (무선 지어냄)', "사양 없는 무선 장비에 다른 장비 값을 가져와 '가능'"]]
table(s, 0.6, 1.35, [0.35, 2.5, 5.9], rows, size=10.5, row_h=0.42, name='Demo table',
      col_align=[C, L, L], bold_first_col=False, hl_rows=(5, 6), hl_color='FDF1F0')
foot(s, '화면에는 개발용 가상 매뉴얼(Corvane·Hollin·Brisa)만 띄운다. 홀드아웃은 점수만, 실제 매뉴얼은 숫자와 문항 문장만. '
     '재생 모드는 캐시로 Ollama 없이 돈다.', x=0.6, y=4.45, w=6.0, h=0.5)

# ================================================================ 14 배운 것
s = new_slide(14, 'TITLE_AND_TWO_COLUMNS', '효과는 코드 판정, 막힌 곳은 그림 쪽 검색', '배운 것과 발전 방향')
cw, gap = 2.75, 0.25
cols = [('효과가 있던 것', ['판정을 코드로: +48.7%p, 반복해도 거의 안 흔들림', '그림을 구조로: H1에서도 F 50 → 76.7', '그림 하나만 잘라 넣기: ⑤ +18.3%p']),
        ('일반화되지 않은 것', ['그림 세부(탭 위치): 홀드아웃에서 치명', '그림 쪽 검색: 새 양식·데이터시트에서 막힘', '가상 흐름도용 입력: 실제 벡터 그림에 안 맞음']),
        ('발전 방향', ['1. 그림 쪽 검색 보강 (흐름도 쪽을 따로 색인)', '2. 탭 위치 추출 보강', '3. 장비 이름 확인 규칙 재검토 (새 홀드아웃 필요)'])]
for i, (tag, items) in enumerate(cols):
    x = 0.6 + i * (cw + gap)
    paras = [P(tag, 11, True, RED)] + [P(t, 11, i == 2 and j == 0, DARK, sb=8, line=1.15, bullet=(i < 2))
                                      for j, t in enumerate(items)]
    card(s, x, 1.35, cw, 2.6, paras, fill=(REDTINT if i == 2 else WHITE), line=(None if i == 2 else LINE), m=0.16,
         name='Lesson %d' % (i + 1))
text(s, 0.6, 4.15, 5.6, 0.75, [P('사후 개선은 하지 않았다. 공식 결과는 한 번 실행한 그대로다.', 14, True, DARK, line=1.15)],
     anchor=MSO_ANCHOR.MIDDLE, name='Quote')

# ================================================================ 15 1·2·3차
s = new_slide(15, 'CUSTOM_5', '2차의 방법을 그림으로 넓히고, B로 넘긴다', '1·2·3차 흐름')
cw, gap = 2.0, 0.25
fl = [('1차', '운동 주의사항 RAG', '당뇨·고혈압·비만. 채점이 가장 힘들었다 → 사람이 채점 안 해도 되는 주제를 찾게 됨', WHITE),
      ('2차', '전원 IC 검증 도우미', '판정 코드화, 값 바꾼 가상 문서, 사전 등록 + 홀드아웃. 세 번 불합격도 그대로 보고', WHITE),
      ('3차 A · 8주', '음향 매뉴얼 (이번)', '표 + 그림으로 확장. 처음 보는 대상으로 홀드아웃, 오답마다 패치 안 함', REDTINT),
      ('3차 B · 12주', '음성 딥페이크 탐지', '평가 도구 src/evalrag와 점검표 7항목을 그대로 이어받는다', BLUE)]
for i, (tag, h, p, f) in enumerate(fl):
    x = 0.6 + i * (cw + gap)
    card(s, x, 1.4, cw, 2.45, [P(tag, 10, True, RED), P(h, 12.5, True, DARK, sb=4, line=1.1),
         P(p, 10, False, MUTED, sb=6, line=1.15)], fill=f, line=(LINE if f == WHITE else None), m=0.14,
         name='Flow %d' % (i + 1))
    if i < 3:
        arrow(s, x + cw + 0.085, 1.4 + 0.3, 'Flow arrow %d' % (i + 1))
text(s, 0.6, 4.05, 5.6, 1.15, [R(('가져온 것 ', 11, True, RED), ('정답을 코드가 계산하는 문항, 가상 문서, 사전 등록·동결, 위험한 오답 먼저 정의', 11, False, DARK), line=1.15),
     R(('고친 것 ', 11, True, RED), ('처음 보는 대상으로 홀드아웃, 개발 오답 규칙은 지표로만, 평가 도구와 도메인 분리', 11, False, DARK), sb=6, line=1.15)],
     name='Carry')

# ================================================================ 16 감사 / 크레딧 (템플릿 20번 장)
D.thanks(16)
sys.exit(save_and_report(D.finish(), args.out, D.notes))
