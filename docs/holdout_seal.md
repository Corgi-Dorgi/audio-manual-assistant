# 홀드아웃 봉인 기록

- 생성: 2026-11-09T10:51:14 · 생성기 커밋 `996d459` · `scripts/make_sets.py holdout`
- 위치: `data/holdout/` (git 제외). 시드는 무작위로 정해 `data/holdout/SEEDS.json`에만 있다.
- **규칙:** 합격선을 `docs/prereg_H1.md`에 등록하고 코드를 동결(태그)하기 전에는 이 파일들을 열지 않는다. 테스트·개발·문항 생성기 점검에도 쓰지 않는다. 연 뒤에는 해시가 아래와 같은지 먼저 확인한다.

| 세트 | 제조사 | 목적 |
|---|---|---|
| H1 | Tessalt | 처음 보는 제조사 |
| H2 | Marrow & Finch | 처음 보는 제조사 + 처음 보는 흐름도 양식 |

| 파일 | SHA-256 |
|---|---|
| `H1/tessalt/manual.pdf` | `c731202c3b5f3f0dfbd82c3e41dfab86a42ecf4a768fedaf182b634e75a2608f` |
| `H1/tessalt/truth.json` | `a23d4151e4e06bbf59ea5e0c6c3a4e857a6959749038f0540895b5b38b0a6f7d` |
| `H2/marrow_and_finch/manual.pdf` | `b62df3234fe9288c822dd42a67993770ef17bbfdcae53e4556671f2f0c7eee50` |
| `H2/marrow_and_finch/truth.json` | `223dc0ffe951fca95c22faa17ac630c456bb3ad303387380c3848dc7ddf0ea00` |
| `SEEDS.json` | `50bd986cf78b8ba900ada58997f5d5eab23fc58f35cef09f01d037f051ff95c7` |
