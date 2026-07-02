"""AnthropicClient：走 NVIDIA Anthropic 相容端點（base_url + auth token 由 .env/env 提供）。
結構化輸出用 prompt-JSON + 手動驗證 + 重試（端點不支援 output_config）。"""
from __future__ import annotations
from typing import TypeVar

from pydantic import BaseModel

from autopodcast.llm.base import LLMError, json_instruction, parse_json

T = TypeVar("T", bound=BaseModel)


class AnthropicClient:
    def __init__(self, default_model: str, json_retries: int = 3):
        import anthropic
        self._client = anthropic.Anthropic()  # 讀 ANTHROPIC_BASE_URL + ANTHROPIC_AUTH_TOKEN
        self.default_model = default_model
        self.json_retries = json_retries

    def _create(self, system: str, user_blocks: list[dict], model: str | None,
                max_tokens: int) -> str:
        resp = self._client.messages.create(
            model=model or self.default_model,
            max_tokens=max_tokens,
            system=system,
            messages=[{"role": "user", "content": user_blocks}],
        )
        parts = [b.text for b in resp.content if getattr(b, "type", None) == "text"]
        return "".join(parts).strip()

    def complete_text(self, system: str, user: str, *,
                      model: str | None = None, max_tokens: int = 4096) -> str:
        return self._create(system, [{"type": "text", "text": user}], model, max_tokens)

    def complete_json(self, system: str, user: str, schema: type[T], *,
                      model: str | None = None, max_tokens: int = 4096) -> T:
        instruction = json_instruction(schema)
        blocks = [{"type": "text", "text": user},
                  {"type": "text", "text": instruction}]
        last_err: Exception | None = None
        for attempt in range(self.json_retries):
            text = self._create(system, blocks, model, max_tokens)
            try:
                return parse_json(text, schema)
            except LLMError as e:
                last_err = e
                # 把錯誤回饋給模型，要求修正
                blocks = [
                    {"type": "text", "text": user},
                    {"type": "text", "text": instruction},
                    {"type": "text", "text":
                        f"你上次的輸出無法解析（{e}）。請只輸出合法 JSON，不要任何其他文字。"},
                ]
        raise LLMError(f"complete_json 連續 {self.json_retries} 次失敗：{last_err}")
