"""FakeLLMClient — returns predetermined responses for testing."""

from __future__ import annotations

from typing import TypeVar

from pydantic import BaseModel

from readweave.exceptions import LLMOutputError

T = TypeVar("T", bound=BaseModel)


class FakeLLMClient:
    """Returns a fixed response dict validated against the requested schema."""

    def __init__(
        self,
        responses: dict[str, dict] | None = None,
        should_fail: bool = False,
    ) -> None:
        self._responses = responses or {}
        self._should_fail = should_fail
        self._call_count = 0

    def complete(self, prompt: str, response_schema: type[T]) -> T:
        self._call_count += 1
        if self._should_fail:
            raise LLMOutputError("Fake LLM failure")

        schema_name = response_schema.__name__
        if schema_name in self._responses:
            return response_schema.model_validate(self._responses[schema_name])

        return response_schema.model_validate(self._default_response(schema_name))

    @property
    def call_count(self) -> int:
        return self._call_count

    @staticmethod
    def _default_response(schema_name: str) -> dict:
        """Provide sensible defaults for known schemas."""
        defaults: dict[str, dict] = {
            "NoteData": {
                "summary": "This is a test summary.",
                "key_points": ["Point 1", "Point 2"],
                "concepts": [
                    {"name": "Concept A", "explanation": "Explanation of A"},
                ],
                "topics": ["AI", "Technology"],
                "entities": ["GPT-4", "OpenAI"],
                "why_it_matters": "It advances the field.",
                "questions_to_explore": ["What are the implications?"],
            },
            "EntityGraph": {
                "nodes": [
                    {"id": "n1", "name": "GPT-4", "type": "technology", "aliases": []},
                    {"id": "n2", "name": "OpenAI", "type": "org", "aliases": []},
                ],
                "edges": [
                    {
                        "source": "n2",
                        "target": "n1",
                        "relation": "created",
                        "evidence": "OpenAI created GPT-4",
                    },
                ],
            },
        }
        if schema_name in defaults:
            return defaults[schema_name]
        return {}
