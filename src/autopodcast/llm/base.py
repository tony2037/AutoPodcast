"""LLM 介面與 JSON 解析工具。

端點限制（NVIDIA LiteLLM gateway）：不支援 output_config/messages.parse，
所以結構化輸出改用「prompt 要求只輸出 JSON + 手動 json.loads + Pydantic 驗證 + 重試」。
"""
from __future__ import annotations
import json
import re
from typing import Protocol, TypeVar, runtime_checkable

from pydantic import BaseModel, ValidationError

T = TypeVar("T", bound=BaseModel)


class LLMError(RuntimeError):
    pass


@runtime_checkable
class LLMClient(Protocol):
    def complete_text(self, system: str, user: str, *,
                      model: str | None = None, max_tokens: int = 4096) -> str: ...

    def complete_json(self, system: str, user: str, schema: type[T], *,
                      model: str | None = None, max_tokens: int = 4096) -> T: ...


_FENCE = re.compile(r"^```(?:json)?\s*|\s*```$", re.MULTILINE)


def extract_json(text: str) -> str:
    """從模型輸出中抽出 JSON：去除 ``` 圍欄，取第一個 { 到最後一個 }。"""
    t = _FENCE.sub("", text).strip()
    start = t.find("{")
    end = t.rfind("}")
    if start == -1 or end == -1 or end < start:
        raise LLMError(f"回應中找不到 JSON 物件：{text[:200]}")
    return t[start:end + 1]


def parse_json(text: str, schema: type[T]) -> T:
    """抽 JSON → json.loads → Pydantic 驗證。失敗拋 LLMError。"""
    raw = extract_json(text)
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as e:
        raise LLMError(f"JSON 解析失敗：{e}；內容：{raw[:200]}") from e
    try:
        return schema.model_validate(data)
    except ValidationError as e:
        raise LLMError(f"schema 驗證失敗：{e}") from e


def json_instruction(schema: type[BaseModel]) -> str:
    """產生「只輸出符合此 schema 的 JSON」指令，附上 JSON schema。"""
    s = json.dumps(schema.model_json_schema(), ensure_ascii=False, indent=2)
    return (
        "你必須只輸出一個符合下列 JSON schema 的 JSON 物件，"
        "不要有任何說明文字、不要 markdown、不要 ``` 圍欄。\n"
        f"JSON schema:\n{s}"
    )
