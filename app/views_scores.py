"""화면 4. 점수판 (개발·H1·H2·현실), 화면 5. 한계. 숫자는 runs/의 결과 파일에서 읽는다 (app/data.py)."""
from __future__ import annotations

import streamlit as st

from app import data


def _pct(x):
    return None if x is None else round(100 * x, 1)


def _dev():
    st.markdown("**개발 300문항** (가상 매뉴얼 3곳, 구성별 1회 실행 · `runs/*/summary.json`)")
    rows = data.dev_table()
    if not rows:
        st.warning("runs/ 결과가 없다")
        return
    base = rows[0]["최빈 기준선"]
    st.dataframe([{k: (round(v, 1) if isinstance(v, float) else v) for k, v in r.items() if k != "최빈 기준선"}
                  for r in rows], hide_index=True, width="stretch")
    st.caption(f"정답률 %, 치명 건수. 최빈 기준선('가능'만 답함) {base:.1f}%, F는 여부형이라 우연 50%. "
               "②c와 ⑤(그림 확대)가 이 데모가 따라가는 두 구성")


def _holdout():
    st.markdown("**홀드아웃 H1 (처음 보는 제조사, 1회, 사전 등록 판정)** · `runs/W7_holdout/H1/prereg_result.json`")
    h1 = data.prereg("H1")
    if not h1:
        st.warning("H1 결과 파일이 없다")
        return
    rows = []
    for c in h1["criteria"]:
        lim = c.get("need", c.get("max"))
        note = ""
        if c["id"] == 4:   # 공식 상한은 부록 A의 4건 (data.OFFICIAL_H1_T_FATAL_MAX 주석)
            note = f"공식 상한 {data.OFFICIAL_H1_T_FATAL_MAX}건 (동결 스크립트 출력 {lim}건)"
            lim = data.OFFICIAL_H1_T_FATAL_MAX
        ok = c["value"] >= lim if c["kind"] == "correct" else c["value"] <= lim
        rows.append({"#": c["id"], "기준": c["name"], "합격선": (f"{lim}/{c['n']} 이상" if c["kind"] == "correct"
                                                             else f"{lim}건 이하"),
                     "결과": c["value"], "통과": "예" if ok else "아니오", "비고": note})
    st.error(f"H1 {h1['headline']}")
    st.dataframe(rows, hide_index=True, width="stretch")
    c2 = data.prereg("H1", "c2c_text")
    h2, h2c = data.prereg("H2"), data.prereg("H2", "c2c_text")
    tab = []
    for setname, cfg, r in (("H1", "⑤ 그래프", h1), ("H1", "②c 글만", c2), ("H2", "⑤ 그래프", h2), ("H2", "②c 글만", h2c)):
        if not r:
            continue
        bt = r["by_type"]
        tab.append({"세트": setname, "구성": cfg, "문항": bt["ALL"]["n"], "전체": _pct(bt["ALL"]["accuracy"]),
                    "T": _pct(bt["T"]["accuracy"]), "F (우연 50)": _pct(bt["F"]["accuracy"]),
                    "TF": _pct(bt["TF"]["accuracy"]), "회피율": _pct(bt["ALL"]["avoid_rate"]), "치명": bt["ALL"]["fatal"]})
    st.dataframe(tab, hide_index=True, width="stretch")
    if h2:
        st.caption(f"H2(처음 보는 흐름도 양식)는 판정하지 않고 기록만 한다: {h2['headline']}. "
                   f"⑤ F 0%는 검색이 흐름도 쪽을 가져오지 못해 '판정 불가'로 물러선 결과다(치명 0은 답을 안 했기 때문). "
                   f"홀드아웃 문서·문항은 이 데모에 표시하지 않는다.")


def _real():
    st.markdown("**현실 확인 (실제 매뉴얼 6개 제품, 그림 문항 33개, 참고 측정)** · `runs/W8_real/report.json`")
    st.warning("라벨 출처: 사람이 붙이지 않았다. Claude가 실제 블록 다이어그램과 본문을 대조해 붙였고, 사용자는 검토하지 않았다. "
               "실제 매뉴얼의 쪽·그림은 저작권 때문에 이 데모에 표시하지 않는다(숫자와 문항 문장만).")
    rep = data.real_report()
    if not rep:
        st.info("현실 확인 결과 파일이 없다")
        return
    names = {"c2c_text": "②c 글만", "c5_graph_crop": "⑤ A: 동결 그대로 (공식)", "c5_graph_vec": "⑤ B: 벡터 그림 어댑터 (사후 변형)"}
    rows = []
    first = next(iter(rep.values()))
    gold = first["gold"]
    n = first["all"]["n"]
    rows.append({"구성": "최빈 기준선 (항상 '가능')", "정답률": _pct(gold["가능"]["n"] / n), "95% 구간": "",
                 "회피율": 0.0, "치명": gold.get("불가", {}).get("n", 0), "정답 그림 쪽 검색": ""})
    for k, v in rep.items():
        a = v["all"]
        rows.append({"구성": names.get(k, k), "정답률": _pct(a["accuracy"]),
                     "95% 구간": f"{_pct(a['ci95'][0])}~{_pct(a['ci95'][1])}", "회피율": _pct(v["avoid_rate"]),
                     "치명": a["fatal"], "정답 그림 쪽 검색": f"{v['retrieved']}/{n}"})
    st.dataframe(rows, hide_index=True, width="stretch")
    ind = data.independent_report()
    if ind:
        st.markdown("**라벨 교차 확인** — 다른 AI 도구(ChatGPT)에 41문항을 블라인드로 줌 · `runs/W8_real/independent_report.json`")
        tab = []
        for k, v in ind.items():
            s = v["sure"]
            ci = data.KAPPA_CI.get(k)
            resc = v["rescore"].get("(b) 도구 라벨", {}).get("c2c_text", {})
            tab.append({"방식": "한 번에" if "한 번에" in k else "제품별", "확실 33 일치": f"{s['agree']}/{s['n']}",
                        "kappa": round(s["kappa"], 2), "kappa 95% (부트스트랩)": f"{ci[0]:.2f}–{ci[1]:.2f}" if ci else "",
                        "도구 라벨로 재채점한 ②c": _pct(resc.get("accuracy"))})
        st.dataframe(tab, hide_index=True, width="stretch")
        st.caption("모델 간 일치이지 정답 검증이 아니다. 어느 라벨로 재도 ②c는 우연 수준, ⑤는 답을 하지 않는다. "
                   "kappa 구간은 비교 스크립트 밖에서 계산(docs/W8_현실확인_결과.md 8절)")
    qs = data.real_question_texts()
    if qs:
        with st.expander(f"현실 확인 문항 문장 {len(qs)}개 (채점에 쓴 확실 문항. 애매한 문항은 빠짐)"):
            st.dataframe(qs, hide_index=True, width="stretch")


def scores():
    st.subheader("4. 점수판")
    st.markdown("> 판정을 코드로 옮겨 +48.7%p, 그림 구조 추출은 그림 문항 정답률을 우연 수준에서 77%로 올렸지만, "
                "치명을 줄이지는 못했고, 처음 보는 양식에서는 검색 단계에서 막혔다.")
    t1, t2, t3, t4 = st.tabs(["개발", "홀드아웃 H1·H2", "현실 확인", "그래프"])
    with t1:
        _dev()
    with t2:
        _holdout()
    with t3:
        _real()
    with t4:
        for f in data.figure_paths():
            st.image(str(f), caption=f.name, width="stretch")


def limits():
    # 글로만 적는 한계. 수치 출처: docs/종합보고_1-8주차.md 4.1~4.3절(H1·H2), 5절(현실 확인), 2.8절(탭 위치 57.8, F 91.1)
    st.subheader("5. 한계")
    st.markdown("""
**처음 보는 흐름도 양식(H2)에서 검색이 그림 쪽을 가져오지 못했다.**
H2의 그림 문항 30개 모두 검색 상위 3쪽에 흐름도 쪽이 없었다. 글 검색은 글자가 적은 그림 쪽을 찾지 못한다.
⑤는 그래프를 쓸 수 없어 모두 '판정 불가'로 물러섰고(F 0%), 치명 0은 안전해진 것이 아니라 답을 안 한 것이다.

**실제 매뉴얼의 그림을 ⑤가 보지 못했다(정답률 0%, 회피 100%).**
동결된 그림 찾기는 래스터 이미지만 잡는데, 실제 블록 다이어그램은 선·상자로 그린 벡터 그림이다.
벡터 그림을 잘라 넣은 사후 변형(B)도 가상 흐름도에 맞춘 추출 프롬프트가 실제 시스템 다이어그램을 다루지 못해 연결된 그래프가 0개였다.
글만 읽는 ②c는 51.5%로 우연 수준이고, '항상 가능'(69.7%)보다 낮다.

**치명은 줄지 않았다.**
H1 그림 문항 치명은 ②c 4건(그림을 안 보고 추측) → ⑤ 5건(그림을 잘못 읽음). 개발에서 탭 위치 정확도 57.8%가
문항 점수(F 91.1%)에 가려졌다가 홀드아웃에서 치명으로 드러났다. 표 문항에서는 무선 장비 값 지어냄이 남았다.

**이 데모의 범위.** 화면의 문서·그림은 개발용 가상 매뉴얼뿐이다. 홀드아웃은 점수만, 실제 매뉴얼은 숫자와 문항 문장만 보여 준다.
재생 모드의 답은 저장된 1회 실행과 같은 응답(캐시)이고, 새 실험 결과가 아니다.

**발전 방향**
1. **그림 쪽 검색 보강** — 흐름도가 있는 쪽을 항상 후보에 넣거나, 뽑은 그래프의 제목·블록 이름으로 그림을 따로 색인한다. 실제 매뉴얼용 벡터 그림 입력·시스템 다이어그램 추출과 함께.
2. 탭 위치 추출 보강 (H1 그림 문항 치명의 원인).
3. 근거 쪽 장비 이름 확인을 규칙으로 넣을지 재검토 (새 홀드아웃 없이는 일반화 근거로 쓰지 않음).
""")
