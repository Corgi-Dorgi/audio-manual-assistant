# 원본 매뉴얼 출처 기록

이 폴더(`data/`)의 원본 PDF는 **로컬 전용**이다. git·발표 자료·데모에 넣지 않는다. 이 목록 파일만 저장소에 올린다.
약관 판단 근거는 `docs/W1_제조사_약관검토.md`. 수집 방법은 브라우저에서 사람이 직접 내려받음(자동 수집 없음).

- 받은 날짜: 2026-11-09 (사용자가 OneDrive에 저장 → 같은 날 이 폴더로 복사·정리)
- 확인한 약관: [Behringer](https://www.behringer.com/en/legal/terms) (2026-10-25 시행) · [Midas](https://www.midasconsoles.com/en/legal/terms) (2026-10-25 시행) · [Allen & Heath](https://www.allen-heath.com/terms-and-conditions-of-use/) (2021-03-01판, 원문 `docs/allen_heath.txt`)
- 내려받은 곳:
  - Behringer 5개: [behringer.com/en/products](https://www.behringer.com/en/products) → 제품 페이지 → Downloads. 일부 제품(FLOW 8, DCX2496)은 사이트에 퀵스타트만 있음 (2026-11-09 사용자 확인). 파일 실제 위치는 `cdn-media.empowertribe.com`
  - Midas·Allen & Heath: 각 제조사 제품 페이지 (정확한 URL 미기록)
- SHA-256은 앞 16자리만 적었다. 전체 값은 `python scripts/hash_raw.py`로 다시 계산한다 (같은 파일인지 확인용)
- '블록 다이어그램 쪽'은 본문 키워드 검색 결과다. 육안으로 확인한 것은 따로 표시했다.

| 파일 | 제조사 | 제품 | 문서 종류 | 장비군 | 쪽수 | 블록 다이어그램 쪽 | 쓰임 | 원래 파일명 | SHA-256 | 비고 |
|---|---|---|---|---|---|---|---|---|---|---|
| `raw/behringer/behringer_x32_user-manual.pdf` | Behringer | X32 | 사용자 매뉴얼 | 믹서 | 75 | 70 (육안 확인) | 본 자료 | `X32.pdf` | `5d1c25ad62c41cef…` |  |
| `raw/behringer/behringer_wing_user-manual_2025-10-20.pdf` | Behringer | WING / COMPACT / RACK | 사용자 매뉴얼 (FW 3.1) | 믹서 | 167 | 없음 | 본 자료 | `User-Manual_WING-series_2025-10-20.pdf` | `2b0f327368438717…` | 블록 다이어그램 없음. 라우팅 화면 그림 위주 |
| `raw/behringer/behringer_xr18_user-manual.pdf` | Behringer | X AIR XR18/X18/XR16/XR12 | 사용자 매뉴얼 | 믹서 | 46 | 43 (X18/XR18 · 44는 XR16/XR12) | 본 자료 | `XR18.pdf` | `82239b33aa3644eb…` |  |
| `raw/behringer/behringer_flow8_quick-start.pdf` | Behringer | FLOW 8 | 퀵스타트 가이드 (다국어) | 믹서 | 37 | 없음 | 보조 | `flow8.pdf` | `916e061ca1aa742c…` | 다국어판. 영어 쪽만 사용 |
| `raw/behringer/behringer_flow8_block-diagram.pdf` | Behringer | FLOW 8 | 블록 다이어그램 | 믹서 | 1 | 1 (육안 확인) | 본 자료 (그림) | `BE-P0DNM-FLOW8-Block-Diagram.pdf` | `57e9bd515ce95c35…` | 제품 페이지 Downloads에서 별도 제공. WING·DCX2496은 블록 다이어그램 없음 (사용자 확인) |
| `raw/behringer/behringer_dcx2496_quick-start.pdf` | Behringer | ULTRADRIVE PRO DCX2496 / DCX2496LE | 퀵스타트 가이드 (다국어) | DSP | 21 | 없음 | 본 자료 (DSP 유일) | `QSG_BE_0825-AAC_DCX2496LE-DCX2496_WW.pdf` | `ae6c0f087e194438…` | 전체 매뉴얼이 아니라 퀵스타트. 다국어판 |
| `raw/midas/midas_m32_user-manual.pdf` | Midas | M32 | 사용자 매뉴얼 | 믹서 | 61 | 52 | 본 자료 | `M32_M_EN.pdf` | `7ab45b5778ba97cd…` |  |
| `raw/allen_heath/ah_sq-5_datasheet.pdf` | Allen & Heath | SQ-5 | 기술 데이터시트 | 믹서 | 7 | 5 (육안 확인) | 본 자료 (사양표·블록 다이어그램) | `SQ-5-Technical-Datasheet_G.pdf` | `ab213bce7a66e61c…` |  |
| `raw/allen_heath/ah_sq_brochure.pdf` | Allen & Heath | SQ 시리즈 | 브로슈어 | 믹서 | 12 | 없음 | 제외 권장 | `SQ-Brochure-AP11417_3_Web.pdf` | `ef698adfc6b01a7d…` | 마케팅 자료. 판정 근거로 부적합 |
| `raw/allen_heath/ah_qu-16_datasheet.pdf` | Allen & Heath | Qu-16 | 기술 데이터시트 (v1.8) | 믹서 | 9 | 5 | 본 자료 (사양표·블록 다이어그램) | `Qu-16-v1.8-Chrome-Technical-Datasheet.pdf` | `ba2cf97dce11e5c9…` |  |
| `raw/allen_heath/ah_qu_getting-started.pdf` | Allen & Heath | Qu 시리즈 | 시작 가이드 (FW 1.9) | 믹서 | 24 | 없음 | 본 자료 | `Qu-Mixer-Getting-Started-Guide-AP10025_2-V1.9-1.pdf` | `8a55299235b9b535…` |  |
