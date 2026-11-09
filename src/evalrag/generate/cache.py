"""모델 호출 결과 캐시 (2차 llm_cache.py 이식, OpenAI 의존 제거). 도메인 무관.

요청 내용(모델·메시지·옵션)이 같으면 SQLite에 저장한 응답을 돌려준다.
채점 코드만 바꿔 다시 채점하거나, 중단된 실행을 이어 갈 때 쓴다 (2차의 '캐시 재채점').
- rep: 반복 측정 번호. 0이 아니면 캐시 열쇠에만 넣어 같은 요청도 반복마다 새로 호출해 따로 저장한다.
- 같은 요청이 동시에 오면 하나만 호출하고 나머지는 그 응답을 쓴다.
"""
from __future__ import annotations

import hashlib
import json
import sqlite3
import threading
from pathlib import Path
from typing import Callable


def request_key(kind: str, req: dict) -> str:
    return hashlib.sha256((kind + json.dumps(req, ensure_ascii=False, sort_keys=True)).encode("utf-8")).hexdigest()


class Cache:
    def __init__(self, path: str | Path):
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(str(path), check_same_thread=False)
        self.lock = threading.Lock()
        self.busy: dict[str, threading.Lock] = {}
        with self.lock:
            self.db.execute("CREATE TABLE IF NOT EXISTS resp (key TEXT PRIMARY KEY, body TEXT)")
            self.db.commit()

    def get(self, key: str):
        with self.lock:
            row = self.db.execute("SELECT body FROM resp WHERE key = ?", (key,)).fetchone()
        return json.loads(row[0]) if row else None

    def put(self, key: str, body) -> None:
        with self.lock:
            self.db.execute("INSERT OR REPLACE INTO resp VALUES (?, ?)", (key, json.dumps(body, ensure_ascii=False)))
            self.db.commit()

    def call(self, kind: str, req: dict, fn: Callable[[], object], rep: int = 0) -> tuple[object, bool]:
        """캐시에 있으면 (응답, True), 없으면 fn()을 불러 저장하고 (응답, False)."""
        k = request_key(kind, {**req, "_rep": rep} if rep else req)
        with self.lock:
            busy = self.busy.setdefault(k, threading.Lock())
        with busy:
            hit = self.get(k)
            if hit is not None:
                return hit, True
            body = fn()
            self.put(k, body)
            return body, False

    def __len__(self) -> int:
        with self.lock:
            return self.db.execute("SELECT COUNT(*) FROM resp").fetchone()[0]
