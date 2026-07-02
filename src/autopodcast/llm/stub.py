"""StubLLMClient：測試用，不連網。依 schema 類型/順序回傳預設物件。"""
from __future__ import annotations
from typing import TypeVar

from pydantic import BaseModel

T = TypeVar("T", bound=BaseModel)


class StubLLMClient:
    def __init__(self, json_by_schema: dict[type, list] | None = None,
                 text_queue: list[str] | None = None):
        # 每個 schema 對應一個佇列，依序 pop
        self._json = {k: list(v) for k, v in (json_by_schema or {}).items()}
        self._text = list(text_queue or [])
        self.calls: list[tuple[str, str]] = []  # (kind, model)

    def complete_text(self, system: str, user: str, *,
                      model: str | None = None, max_tokens: int = 4096) -> str:
        self.calls.append(("text", model or ""))
        if not self._text:
            return ""
        return self._text.pop(0)

    def complete_json(self, system: str, user: str, schema: type[T], *,
                      model: str | None = None, max_tokens: int = 4096) -> T:
        self.calls.append(("json", model or ""))
        q = self._json.get(schema)
        if not q:
            raise KeyError(f"StubLLMClient 沒有為 {schema.__name__} 準備回應")
        return q.pop(0)
