"""QwenClient — DashScope OpenAI-compatible LLM adapter."""

from __future__ import annotations

import json
import logging
from typing import TypeVar

from openai import OpenAI
from pydantic import ValidationError

from readweave.exceptions import LLMOutputError

logger = logging.getLogger(__name__)

T = TypeVar("T")

_DASHSCOPE_BASE_URL = "https://dashscope.aliyuncs.com/compatible-mode/v1"


class QwenClient:
    """LLMClient adapter using Qwen via DashScope OpenAI-compatible API."""

    def __init__(self, api_key: str, model: str = "qwen-max") -> None:
        self._client = OpenAI(api_key=api_key, base_url=_DASHSCOPE_BASE_URL)
        self._model = model

    def complete(self, prompt: str, response_schema: type[T]) -> T:
        """Send prompt to Qwen and return a validated Pydantic model instance."""
        for attempt in range(2):
            try:
                raw = self._call_api(prompt)
                logger.debug("Raw LLM response (attempt %d): %s", attempt + 1, raw)
                parsed = json.loads(raw)
                return response_schema.model_validate(parsed)  # type: ignore[attr-defined,no-any-return]
            except (json.JSONDecodeError, ValidationError) as e:
                if attempt == 0:
                    logger.warning("LLM output invalid (attempt 1), retrying: %s", e)
                    continue
                raise LLMOutputError(f"LLM output failed validation after retry: {e}") from e
        raise LLMOutputError("LLM output failed after max retries")

    def _call_api(self, prompt: str) -> str:
        """Make the actual API call and return raw content string."""
        response = self._client.chat.completions.create(
            model=self._model,
            messages=[
                {
                    "role": "system",
                    "content": "You are an AI assistant that responds only in valid JSON.",
                },
                {"role": "user", "content": prompt},
            ],
            response_format={"type": "json_object"},
            extra_body={"enable_thinking": False},
        )
        content = response.choices[0].message.content
        if content is None:
            raise LLMOutputError("LLM returned empty response")
        return content
