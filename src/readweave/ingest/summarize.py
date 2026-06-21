"""Summarizer — call LLM to produce NoteData from article text."""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING

from readweave.models import NoteData

if TYPE_CHECKING:
    from readweave.interfaces.llm_client import LLMClient
    from readweave.models import Article

logger = logging.getLogger(__name__)

_SUMMARIZE_PROMPT = """你是一个专业的阅读笔记助手。请分析以下文章，生成结构化的阅读笔记。

文章标题：{title}
文章正文：
{text}

请以 JSON 格式输出，包含以下字段：
- summary: 3句话的文章摘要
- key_points: 关键要点列表（3-7个）
- concepts: 文章涉及的核心概念列表，每个概念包含 name 和 explanation
- topics: 文章主题标签列表（2-5个）
- entities: 文章提到的实体名称列表（人名、组织、技术、产品等）
- why_it_matters: 1-2句话说明这篇文章的意义
- questions_to_explore: 值得深入探索的问题列表（2-4个）

请确保输出为有效的 JSON 格式。"""


class Summarizer:
    """Generate a structured NoteData summary via the LLM."""

    def __init__(self, llm_client: LLMClient) -> None:
        self._llm = llm_client

    def summarize(self, article: Article) -> NoteData:
        """Summarize article text into NoteData."""
        prompt = _SUMMARIZE_PROMPT.format(
            title=article.title,
            text=article.clean_text[:8000],
        )
        logger.info("Summarizing article %s", article.id)
        return self._llm.complete(prompt, NoteData)
