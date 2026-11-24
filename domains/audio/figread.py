"""6주차: 그림 항목(figure_condition)을 그림에서 읽는 두 방식 (②c → ④c·⑤ = 그림 효과).

공통 설계 (2026-11-16):
- 표 값·경로 항목은 ②c와 같은 14b 추출(같은 프롬프트·같은 발췌 → 캐시)을 그대로 쓴다. 그림 항목만 그림에서 다시 읽어 바꿔 넣는다.
  그래서 ②c → ④c·⑤의 차이는 '그림 항목을 무엇으로 읽었는가'뿐이다. T 문항(그림 항목 없음)은 ②c와 같다.
- 그림은 검색된 쪽(상위 3쪽) 중 그림이 있는 쪽에서만 찾는다. 정답 그림 쪽이 검색되지 않으면 그림 항목이 없다 → 판정 불가.
- ④c (image): 비전 모델이 질문의 그림 조건과 그림 이미지를 보고 참·거짓을 적는다 (prompts/figread_v1.md).
- ⑤ (graph): 색인 때 흐름도를 그래프 JSON으로 뽑아 두고(prompts/graph_v1.md, scripts/extract_graphs.py),
  질문 때는 질문한 장비·흐름도 제목의 그래프를 찾아 코드가 조건을 계산한다 (flow_check). 비전 모델은 질문을 보지 않는다.
- 장비 이름이 다른 항목은 ②c와 같이 extract.filter_device가 버린다.
"""
from __future__ import annotations

import json
from pathlib import Path

from domains.audio.decide import FIG, asked_device
from evalrag.generate.extract import Item, parse_items, same_device
from evalrag.generate.prompt import Prompt
from evalrag.questions import Question

ROOT = Path(__file__).resolve().parents[2]
VLM = "qwen2.5vl:7b"
VLM_OPTS = {"num_ctx": 16384, "num_predict": 1500}   # 쪽 이미지 3장(150dpi)이면 8k를 넘는다


def _title_ok(found: str, title: str) -> bool:
    return title.lower() in (found or "").lower()


def flow_check(chain: list[str], after: dict[str, str], fig: dict) -> bool | None:
    """그래프(본선 순서 + 송출별 '갈라지는 지점 바로 앞 블록')로 흐름도 조건을 계산. 그래프에 필요한 것이 없으면 None.
    정답 생성(questions._flow_checks, flowgraph.ChannelFlow)과 같은 정의: 탭 k = chain[k] 바로 뒤에서 갈라짐."""
    up = [b.strip().upper() for b in chain]
    idx = {b: i for i, b in enumerate(up)}
    fam = fig["family"]
    if fam == "flow.order":
        a, b = fig["first"], fig["then"]
        return idx[a] < idx[b] if a in idx and b in idx else None
    send = {k.strip().upper(): (v or "").strip().upper() for k, v in after.items()}.get(fig["send"].upper())
    if send is None or send not in idx:
        return None
    k = idx[send]
    if fam == "flow.prefader":
        return k < idx["FADER"] if "FADER" in idx else None
    if fam == "flow.through":
        return fig["block"] in up[1:k + 1]
    raise ValueError(fam)


# ---------- ⑤ 그래프 ----------
def load_graphs(name: str, docs: list[str], base: Path | None = None) -> dict[tuple[str, int], list[dict]]:
    """(문서, 쪽) → 그 쪽에서 뽑은 그림 그래프 목록. base = 그래프 상위 폴더 (기본 개발 runs/W6/graphs,
    세트별 경로는 domains/audio/sets.graphs_base)."""
    base = base or ROOT / "runs" / "W6" / "graphs"
    out = {}
    for d in docs:
        raw = json.loads((base / name / f"{d}.json").read_text(encoding="utf-8"))
        out |= {(d, int(p)): figs for p, figs in raw.items()}
    return out


def parse_graphs(text: str | None) -> list[dict]:
    """비전 모델 출력 → [{device, title, chain, after}] (깨진 그림은 버림)."""
    from evalrag.generate.parse import _THINK, _find_json
    obj = _find_json(_THINK.sub("", text or "")) or {}
    figs = obj.get("figures", [])
    out = []
    for f in figs if isinstance(figs, list) else []:
        if not isinstance(f, dict) or not isinstance(f.get("chain"), list):
            continue
        after = {}
        for s in f.get("sends") or []:
            if isinstance(s, dict) and isinstance(s.get("name"), str):
                after[s["name"]] = str(s.get("after") or "")
        out.append({"device": str(f.get("device") or ""), "title": str(f.get("title") or ""),
                    "chain": [str(b) for b in f["chain"]], "after": after})
    return out


def graph_item(q: Question, graphs: dict, pages: list[tuple[str, int]]) -> tuple[Item | None, dict]:
    """검색된 쪽의 그래프 중 질문한 장비·제목의 것으로 조건을 계산한 그림 항목. (항목, 기록)"""
    dev = asked_device(q)
    for d, p in pages:
        for g in graphs.get((d, p), []):
            name = f"{g['device']} {g['title']}"
            if same_device(name, dev) and _title_ok(name, q.meta["figure"]):
                ok = flow_check(g["chain"], g["after"], q.meta["fig"])
                rec = {"page": [d, p], "graph": g, "value": ok}
                return (None if ok is None else Item(dev, FIG, ok, "", d, p)), rec
    return None, {"page": None}


# ---------- ④c 이미지 직접 ----------
def figread_request(q: Question, imgs: list[tuple[str, int, bytes]], prompt: Prompt) -> tuple[str, str, list[bytes]]:
    heads = "\n".join(f"- 이미지 {i}: [doc={d} page={p}]" for i, (d, p, _) in enumerate(imgs, 1)) or "(그림 없음)"
    cond = f"'{q.meta['figure']}' 흐름도에서 다음이 맞는가: {q.meta['check']}"
    user = prompt.user.format(question=q.text, condition=cond, images=heads)
    return prompt.system, user, [b for _, _, b in imgs]


def image_items(raw: str) -> list[Item]:
    """④c 출력의 그림 항목. 요청한 항목이 figure_condition 하나뿐이므로, name을 다르게 적은 참·거짓 항목도 그림 항목으로 받는다.
    (2026-11-16: 첫 실행에서 비전 모델이 150건 모두 name에 흐름도 제목을 적어 전부 버려졌다(정답률 50.3%, F 회피 100%).
    parse.py의 '관대하게 받는 것'과 같은 파서 규칙으로 고치고 캐시로 다시 채점했다. 첫 결과는 docs/W6_그림읽기.md에 기록)
    장비 이름 거르기는 그대로 적용된다."""
    items, _, _ = parse_items(raw)
    return [Item(it.device, FIG, it.value, "", it.doc, it.page) for it in (items or []) if isinstance(it.value, bool)]

