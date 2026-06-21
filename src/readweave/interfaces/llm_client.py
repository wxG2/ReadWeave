"""LLMClient interface — structured LLM completions with schema validation."""

from __future__ import annotations

from typing import Protocol, TypeVar, runtime_checkable

T = TypeVar("T")


@runtime_checkable
class LLMClient(Protocol):
    """Complete a prompt and return a validated Pydantic model instance."""

    def complete(self, prompt: str, response_schema: type[T]) -> T: ...
