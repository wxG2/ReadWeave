"""EntityExtractor — call LLM to extract entities and relations."""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING

from readweave.models import EntityGraph

if TYPE_CHECKING:
    from readweave.interfaces.llm_client import LLMClient
    from readweave.models import Article

logger = logging.getLogger(__name__)

_ENTITY_PROMPT = """你是一个知识图谱构建助手。请从以下文章中提取实体和关系。

文章标题：{title}
文章正文：
{text}

请以 JSON 格式输出，包含以下字段：
- nodes: 实体节点列表，每个节点包含：
  - id: 唯一标识（小写、下划线分隔）
  - name: 实体名称
  - type: 实体类型（article, concept, topic, entity, technology, person, org）
  - aliases: 别名列表
- edges: 关系边列表，每条边包含：
  - source: 源节点 id
  - target: 目标节点 id
  - relation: 关系类型
  - evidence: 支持该关系的文章原文片段

请确保输出为有效的 JSON 格式。"""


class EntityExtractor:
    """Extract an EntityGraph from article text via the LLM."""

    def __init__(self, llm_client: LLMClient) -> None:
        self._llm = llm_client

    def extract(self, article: Article) -> EntityGraph:
        """Extract entities and relations from article text."""
        prompt = _ENTITY_PROMPT.format(
            title=article.title,
            text=article.clean_text[:8000],
        )
        logger.info("Extracting entities from article %s", article.id)
        return self._llm.complete(prompt, EntityGraph)
