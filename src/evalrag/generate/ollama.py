"""로컬 Ollama 호출 (텍스트·비전 채팅, 임베딩) + 캐시. 도메인 무관.

- 서버는 scripts/start_ollama.ps1 로 띄운다 (트레이 앱은 시작 실패, 1주차 기록).
- 채팅은 temperature 0, seed 0 고정. 그래도 GPU에서 결과가 조금씩 달라질 수 있어 응답은 캐시에 남긴다.
- 그림은 base64로 보내되, 캐시 열쇠에는 그림의 SHA-256만 넣는다 (열쇠가 커지지 않게).
- 14b와 비전 7b는 동시에 안 올라가므로(전환 15~21초) 호출하는 쪽에서 모델별로 묶어 부른다.
"""
from __future__ import annotations

import base64
import hashlib

import numpy as np
import requests

from evalrag.generate.cache import Cache, request_key

HOST = "http://localhost:11434"
NUM_CTX = 8192


class Ollama:
    def __init__(self, cache: Cache, host: str = HOST, timeout: int = 3600):
        self.cache, self.host, self.timeout = cache, host, timeout

    def _post(self, path: str, body: dict) -> dict:
        r = requests.post(self.host + path, json=body, timeout=self.timeout)
        r.raise_for_status()
        return r.json()

    def chat(self, model: str, system: str, user: str, images: list[bytes] = (), json_mode: bool = True,
             options: dict | None = None, rep: int = 0) -> tuple[str, dict]:
        """반환: (응답 문자열, {입력토큰, 출력토큰, 초, 캐시})"""
        opts = {"temperature": 0, "seed": 0, "num_ctx": NUM_CTX, **(options or {})}
        msgs = [{"role": "system", "content": system}, {"role": "user", "content": user}]
        key_req = {"model": model, "messages": msgs, "options": opts, "json": json_mode,
                   "images": [hashlib.sha256(b).hexdigest() for b in images]}

        def call():
            body = {"model": model, "messages": [msgs[0], {**msgs[1], "images": [base64.b64encode(b).decode()
                                                                                   for b in images]}],
                    "stream": False, "options": opts}
            if not images:
                body["messages"][1].pop("images")
            if json_mode:
                body["format"] = "json"
            r = self._post("/api/chat", body)
            return {"text": r["message"]["content"], "in": r.get("prompt_eval_count"), "out": r.get("eval_count"),
                    "sec": (r.get("total_duration") or 0) / 1e9}

        hit, cached = self.cache.call("chat", key_req, call, rep)
        return hit["text"], {"입력토큰": hit["in"], "출력토큰": hit["out"], "초": hit["sec"], "캐시": cached}

    def embed(self, model: str, texts: list[str], batch: int = 32) -> np.ndarray:
        """문장마다 따로 캐시하고 없는 것만 요청. 반환: 정규화된 벡터 (n, d)."""
        keys = [request_key("emb", {"model": model, "text": t}) for t in texts]
        got = {k: self.cache.get(k) for k in set(keys)}
        todo = list({k: t for k, t in zip(keys, texts) if got[k] is None}.items())
        for i in range(0, len(todo), batch):
            part = todo[i:i + batch]
            r = self._post("/api/embed", {"model": model, "input": [t for _, t in part]})
            for (k, _), v in zip(part, r["embeddings"]):
                got[k] = v
                self.cache.put(k, v)
        vecs = np.asarray([got[k] for k in keys], dtype=np.float32)
        return vecs / np.maximum(np.linalg.norm(vecs, axis=1, keepdims=True), 1e-12)
