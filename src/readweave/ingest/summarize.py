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

请以 JSON 格式输出，严格遵循以下 schema：
- summary (string): 文章摘要，一个完整的字符串（不是列表），3句话合并为一段
- key_points (array of string): 关键要点，3-7个字符串
- concepts (array of object): 核心概念，每个对象包含 "name"(string) 和 "explanation"(string)
- topics (array of string): 主题标签，2-5个
- entities (array of string): 实体名称（人名、组织、技术、产品等）
- why_it_matters (string): 1-2句话说明意义，一个完整的字符串
- questions_to_explore (array of string): 值得深入探索的问题，2-4个

注意：summary 和 why_it_matters 必须是单个字符串，不是数组。"""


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
