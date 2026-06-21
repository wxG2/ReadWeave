# ReadWeave 新版分阶段实现提示词

## 使用规则

每次开始一个新阶段前，都先把下面这段作为固定前缀发给 Claude Code：

```text
请先阅读并遵守以下文件：
- CLAUDE.md
- docs/PRODUCT_SPEC.md
- docs/ARCHITECTURE.md
- docs/ROADMAP.md
- docs/DECISIONS.md
- docs/KARPATHY_KB_NOTES.md

注意：ReadWeave 的核心目标已经从 “top-N related unread articles” 调整为 “knowledge cluster placement + read-status overlay”。

也就是说：
1. 新文章进入后，首先要被放入一个或多个 knowledge clusters。
2. unread/read 只是 graph 和 cluster 页面上的状态覆盖层，不是主目标。
3. top-N related articles 可以保留为辅助信息，但不能作为核心架构。
4. MVP 仍然保持简单：SQLite + Markdown/Obsidian + Chroma + NetworkX/JSON，不引入 Neo4j、Qdrant、LangGraph、Celery、复杂前端。
5. 所有外部依赖必须通过 interfaces/ 和 adapters/ 隔离。
6. 所有 LLM 输出必须用 Pydantic schema 校验。
7. 完成后必须运行 ruff、mypy、pytest，并总结改动。
```

---

# Phase 0 — 文档同步检查与实现前审查

```text
请不要立刻写业务代码。请先做一次实现前审查，确认当前文档已经完全从 “top-N related unread articles” 改为 “knowledge cluster placement + read-status overlay”。

请检查并必要时修订以下内容：

1. PRODUCT_SPEC.md
   - Goal 3 必须是 Knowledge graph placement / Knowledge cluster placement。
   - User Stories 必须包含 cluster assignment、cluster-level knowledge map、read-status overlay。
   - top-N related articles 只能作为辅助 section，不能作为核心目标。

2. ARCHITECTURE.md
   - weave/ 的职责必须是 “Place article into knowledge graph and clusters”。
   - 目录中需要包含：
     - weave/similarity.py
     - weave/entity_extract.py
     - weave/cluster_assigner.py
     - weave/graph_builder.py
     - weave/read_overlay.py
   - vault/wiki/ 必须拆成：
     - vault/wiki/articles/
     - vault/wiki/clusters/
     - vault/wiki/concepts/
     - vault/wiki/index.md
     - vault/wiki/log.md

3. ROADMAP.md
   - Phase 1 必须包含 ClusterAssigner、ClusterPageRenderer、GET /clusters、GET /clusters/{id}、GET /graph/article/{id}。
   - GET /related/{id} 可以作为兼容接口或后续可选项，不能作为核心 milestone。

4. DECISIONS.md
   - 必须包含 ADR：Knowledge cluster placement over top-N recommendation。
   - 必须包含 ADR：Article notes plus generated cluster pages。

5. KARPATHY_KB_NOTES.md
   - 必须说明 ReadWeave 使用 hybrid structure：
     - article notes preserve source traceability
     - cluster/concept pages provide topic-level synthesis and reading-state overview

6. CLAUDE.md
   - 修正 Python 3.11+ 与 `type X = ...` 的冲突。
   - 明确 ReadWeave 的核心不是 top-N unread recommendation。

输出：
- 请列出你修改了哪些文档。
- 请列出最终确认的 MVP 范围。
- 完成后停止，不要开始写项目代码。
```

---

# Phase 1 — 项目骨架与工程基础

```text
请根据更新后的文档搭建 ReadWeave 的最小项目骨架。目标是创建一个可以启动、可以测试、但还没有真实业务逻辑的工程。

要求：

1. 使用 uv 管理项目。
2. Python 使用 3.11+，不要使用 Python 3.12-only syntax。
3. 创建标准 src-layout：
   - src/readweave/
   - tests/
   - vault/
   - data/

4. 创建源码模块：
   - src/readweave/config.py
   - src/readweave/models.py
   - src/readweave/interfaces/
   - src/readweave/adapters/
   - src/readweave/ingest/
   - src/readweave/weave/
   - src/readweave/notes/
   - src/readweave/store/
   - src/readweave/api/
   - src/readweave/cli.py

5. weave/ 下必须包含：
   - similarity.py
   - entity_extract.py
   - cluster_assigner.py
   - graph_builder.py
   - read_overlay.py

6. notes/ 下必须包含：
   - article_renderer.py
   - cluster_renderer.py
   - concept_renderer.py
   - vault_writer.py

7. vault 目录结构必须是：
   - vault/raw/articles/
   - vault/wiki/articles/
   - vault/wiki/clusters/
   - vault/wiki/concepts/
   - vault/wiki/index.md
   - vault/wiki/log.md

8. data 目录结构必须是：
   - data/readweave.db
   - data/chroma/
   - data/graph.json

9. 创建 FastAPI app：
   - GET /health 返回 200
   - app 必须由 create_app() 创建

10. 创建基础测试：
   - tests/test_api/test_health.py
   - 确认 GET /health 通过

11. 配置：
   - pyproject.toml
   - ruff
   - mypy
   - pytest
   - pytest-cov
   - .env.example
   - .gitignore

12. 不要实现真实抓取、LLM、向量库、图谱逻辑。
13. 只创建清晰接口、空实现、TODO 和最小可运行结构。

完成后运行：
- uv sync
- uv run ruff format .
- uv run ruff check .
- uv run mypy src/
- uv run pytest

输出：
- 项目树摘要
- 已创建文件列表
- 测试结果
- 下一阶段建议
```

---

# Phase 2 — 核心模型、状态机、接口与幂等规则

```text
请实现 ReadWeave 的核心 Pydantic models、接口定义、状态机和幂等规则。不要实现真实外部服务。

目标：
建立稳定的数据结构，使后续 ingest、weave、notes、store 都围绕这些模型工作。

需要实现：

1. models.py 中定义以下模型：

   ArticleStatus:
   - inbox
   - fetched
   - noted
   - indexed
   - unread
   - reading
   - read
   - archived
   - failed

   Article:
   - id
   - canonical_url
   - original_url
   - title
   - author
   - account
   - publish_date
   - captured_at
   - updated_at
   - clean_text
   - raw_path
   - note_path
   - status
   - failed_step
   - last_error

   FetchResult:
   - original_url
   - canonical_url
   - status_code
   - raw_html
   - clean_text
   - title
   - author
   - account
   - publish_date
   - fetched_at

   NoteData:
   - summary
   - key_points
   - concepts
   - topics
   - entities
   - why_it_matters
   - questions_to_explore

   EntityNode:
   - id
   - name
   - type
   - aliases

   EntityEdge:
   - source
   - target
   - relation
   - evidence

   EntityGraph:
   - nodes
   - edges

   KnowledgeCluster:
   - id
   - name
   - summary
   - concepts
   - article_ids
   - created_at
   - updated_at

   ClusterAssignment:
   - article_id
   - cluster_id
   - cluster_name
   - confidence
   - reasons

   GraphPlacementResult:
   - article_id
   - assigned_clusters
   - related_articles
   - new_concepts
   - updated_concepts

   ReadStatusOverlay:
   - cluster_id
   - unread_article_ids
   - reading_article_ids
   - read_article_ids
   - generated_note_paths

   RelatedArticle:
   - id
   - title
   - status
   - score
   - connection_reason

2. 实现 URL canonicalization：
   - 新建 src/readweave/ingest/url_utils.py
   - canonicalize_url(url: str) -> str
   - make_article_id(canonical_url: str) -> str
   - article_id 使用 canonical_url 的稳定 hash，不使用 uuid4
   - 同一 URL 重复提交必须得到同一个 article_id

3. interfaces/ 中定义：
   - Fetcher
   - LLMClient
   - Embedder
   - VectorIndex
   - GraphStore
   - ArticleRepository interface 或 repository protocol
   - Clock interface 可选，用于测试时间

4. GraphStore 接口需要支持：
   - add_node
   - add_edge
   - get_node
   - neighbors
   - find_clusters_for_article
   - find_articles_in_cluster
   - save
   - load

5. VectorIndex 接口需要支持：
   - upsert
   - query
   - get
   - delete 可选

6. 所有接口使用 typing.Protocol。
7. interfaces/ 不能 import 外部库。
8. 不要实现真实 adapter。

9. 测试：
   - test_url_utils.py：同一 URL hash 稳定；常见 query 参数处理一致。
   - test_models.py：ArticleStatus、KnowledgeCluster、ClusterAssignment 能正常校验。
   - test_interfaces_imports.py：interfaces 不依赖外部库。

完成后运行：
- uv run ruff format .
- uv run ruff check .
- uv run mypy src/
- uv run pytest

输出：
- 新增模型摘要
- 状态机说明
- 幂等规则说明
- 测试结果
```

---

# Phase 3 — SQLite Repository 与文章状态流转

```text
请实现 SQLite 元数据存储层。目标是让 Article 可以被可靠存储、查询、去重和更新状态。

要求：

1. 使用 Python stdlib sqlite3，除非 docs/DECISIONS.md 已经明确改为 aiosqlite。
2. 实现 src/readweave/store/repository.py。
3. 实现 ArticleRepository：
   - init_db()
   - insert_or_get_by_url(original_url: str, canonical_url: str, article_id: str)
   - upsert_article(article: Article)
   - get(article_id: str) -> Article | None
   - get_by_canonical_url(canonical_url: str) -> Article | None
   - list(status: ArticleStatus | None = None) -> list[Article]
   - update_status(article_id, status)
   - update_paths(article_id, raw_path=None, note_path=None)
   - mark_failed(article_id, failed_step, last_error)
   - update_timestamps

4. 表结构至少包含：
   - id
   - canonical_url unique
   - original_url
   - title
   - author
   - account
   - publish_date
   - captured_at
   - updated_at
   - clean_text
   - raw_path
   - note_path
   - status
   - failed_step
   - last_error

5. 必须保证：
   - 同一 canonical_url 不会插入两条文章。
   - raw_path 已存在时不会被覆盖。
   - read 状态只能通过显式 mark_read 或 update_status 触发，不能在 pipeline 中自动变 read。

6. 增加迁移模块：
   - src/readweave/store/migrations.py
   - 简单 version table 即可，不要引入 Alembic。

7. 测试：
   - 使用 tmp_path 创建临时 db。
   - 测试重复 URL 去重。
   - 测试状态更新。
   - 测试 failed_step / last_error。
   - 测试 list(status=unread)。

完成后运行：
- uv run ruff format .
- uv run ruff check .
- uv run mypy src/
- uv run pytest

输出：
- SQLite schema 摘要
- repository 方法列表
- 去重和失败恢复行为说明
```

---

# Phase 4 — Fetcher、Extractor 与 Raw Source 保存

```text
请实现文章抓取和正文提取阶段。目标是：给定一个微信公众号文章 URL，能抓取 HTML、提取正文和元数据，并把 raw source 写入 vault/raw/articles/，但不要覆盖已存在 raw 文件。

要求：

1. 实现 TrafilaturaFetcher：
   - src/readweave/adapters/trafilatura_fetcher.py
   - 使用 httpx 获取 HTML
   - 使用 trafilatura 提取正文
   - 输出 FetchResult
   - 如果正文为空，抛出 FetchError 或返回明确失败状态

2. 实现 PlaywrightFetcher：
   - src/readweave/adapters/playwright_fetcher.py
   - 作为 fallback
   - 如果 Playwright 未安装，应给出清晰错误，不影响基础测试

3. 实现 CompositeFetcher：
   - 优先 TrafilaturaFetcher
   - 失败或正文为空时尝试 PlaywrightFetcher
   - 两者都失败时抛出 FetchError

4. 实现 ArticleExtractor：
   - src/readweave/ingest/extract.py
   - 输入 FetchResult
   - 输出 Article
   - 使用 canonical_url hash 作为 article_id
   - 状态流转：inbox -> fetched

5. 实现 RawSourceWriter：
   - 可以放在 notes/vault_writer.py 或单独 src/readweave/ingest/raw_writer.py
   - 写入 vault/raw/articles/{article_id}.html
   - write-once，不覆盖
   - 如果文件已存在，直接返回已有路径

6. 不要在本阶段调用 LLM。
7. 不要在本阶段调用 Chroma。
8. 不要在本阶段更新 graph。

9. 测试：
   - 使用 fixture HTML，不做真实网络请求。
   - FakeFetcher 返回固定 FetchResult。
   - 测试 raw 文件 write-once。
   - 测试 extract 后 Article 字段完整。
   - 测试失败时 repository.mark_failed 被调用。

完成后运行：
- uv run ruff format .
- uv run ruff check .
- uv run mypy src/
- uv run pytest

输出：
- 抓取流程说明
- fallback 机制说明
- raw source 写入规则
```

---

# Phase 5 — LLM 笔记生成与实体/概念抽取

```text
请实现 LLM 相关的结构化输出流程。目标是从 Article.clean_text 生成 NoteData 和 EntityGraph，但所有 LLM 输出必须经过 Pydantic 校验。

要求：

1. 实现 LLMClient interface 的 fake 和真实 adapter：
   - tests/fakes/fake_llm_client.py
   - src/readweave/adapters/qwen_client.py

2. QwenClient：
   - 通过 settings 读取 DASHSCOPE_API_KEY、DASHSCOPE_LLM_MODEL、DASHSCOPE_TURBO_MODEL。
   - 使用 OpenAI-compatible API。
   - complete(prompt, response_schema) 必须返回 Pydantic 模型实例。
   - JSON parse 或 schema validation 失败时重试一次。
   - 第二次失败抛出 LLMOutputError。
   - DEBUG 日志记录 raw response。

3. 实现 Summarizer：
   - src/readweave/ingest/summarize.py
   - 输入 Article
   - 输出 NoteData
   - prompt 要适合中文微信公众号文章
   - 输出字段必须包含 summary、key_points、concepts、topics、entities、why_it_matters、questions_to_explore

4. 实现 EntityExtractor：
   - src/readweave/weave/entity_extract.py
   - 输入 Article
   - 输出 EntityGraph
   - 节点至少支持 article、concept、topic、entity、technology、person、org
   - 边需要包含 relation 和 evidence

5. 测试：
   - 所有单元测试使用 FakeLLMClient，不调用真实 API。
   - 测试 NoteData schema 校验。
   - 测试 EntityGraph schema 校验。
   - 测试 LLM 输出非法 JSON 时能抛出错误。
   - 测试 Summarizer 和 EntityExtractor 不直接 import qwen/openai SDK。

6. 不要在本阶段写 Markdown。
7. 不要在本阶段实现 cluster assignment。

完成后运行：
- uv run ruff format .
- uv run ruff check .
- uv run mypy src/
- uv run pytest

输出：
- LLM schema 列表
- prompt 文件位置
- fake 测试说明
```

---

# Phase 6 — Embedding、VectorIndex 与相似上下文检索

```text
请实现向量检索层。注意：向量检索在新版设计中只是 cluster assignment 的辅助输入，不是最终产品目标。

目标：
给定新文章，找到语义相似的历史文章，为 ClusterAssigner 提供候选上下文。

要求：

1. 实现 Embedder：
   - src/readweave/adapters/st_embedder.py
   - 默认模型使用 settings.EMBEDDING_MODEL
   - 默认 BAAI/bge-small-zh-v1.5
   - 外部库 sentence_transformers 只能在 adapter 中 import

2. 实现 FakeEmbedder：
   - tests/fakes/fake_embedder.py
   - 返回稳定向量，便于测试

3. 实现 ChromaIndex：
   - src/readweave/adapters/chroma_index.py
   - persistent path 来自 settings.DATA_PATH / "chroma"
   - upsert(id, vector, metadata)
   - query(vector, top_k, filter=None)
   - get(id)

4. 实现 FakeVectorIndex：
   - tests/fakes/fake_vector_index.py

5. 实现 VectorSimilarity：
   - src/readweave/weave/similarity.py
   - 输入 Article
   - 输出 list[RelatedArticle]
   - 不要在这里 prioritise unread
   - unread/read 只作为 metadata 返回，不在这里决定主逻辑
   - 相似文章结果仅作为 ClusterAssigner 的辅助证据

6. 测试：
   - 使用 FakeEmbedder 和 FakeVectorIndex。
   - 测试 upsert/query。
   - 测试 VectorSimilarity 返回相关候选。
   - 测试没有任何历史文章时返回空列表。
   - 测试 similarity.py 不直接 import chromadb 或 sentence_transformers。

完成后运行：
- uv run ruff format .
- uv run ruff check .
- uv run mypy src/
- uv run pytest

输出：
- 向量检索接口说明
- 为什么它只是 cluster assignment 的辅助输入
- 测试结果
```

---

# Phase 7 — Knowledge Cluster Placement 与 GraphStore

```text
请实现 ReadWeave 的核心图谱归位逻辑：新文章进入后，被放入一个或多个 knowledge clusters，而不是只返回 top-N unread related articles。

目标：
构建 NetworkX + JSON graph backend，并实现 ClusterAssigner、GraphBuilder、ReadStatusOverlay。

要求：

1. 实现 NetworkxGraph：
   - src/readweave/adapters/networkx_graph.py
   - 使用 NetworkX
   - 持久化到 data/graph.json
   - node-link JSON 格式
   - 实现 GraphStore interface

2. 图节点类型至少支持：
   - article
   - cluster
   - concept
   - topic
   - entity
   - note

3. 图边类型至少支持：
   - BELONGS_TO: article -> cluster
   - MENTIONS: article -> entity
   - EXPLAINS: article -> concept
   - ABOUT: article -> topic
   - SIMILAR_TO: article -> article
   - PART_OF: concept -> cluster
   - HAS_NOTE: article -> note

4. 实现 ClusterAssigner：
   - src/readweave/weave/cluster_assigner.py
   - 输入：
     - Article
     - NoteData
     - EntityGraph
     - list[RelatedArticle]
     - existing clusters from GraphStore
   - 输出 GraphPlacementResult
   - 分配逻辑 MVP 可以简单：
     - 如果 topics/concepts 与已有 cluster name/concepts 重合，则归入已有 cluster
     - 如果语义相似文章已经属于某 cluster，则继承该 cluster
     - 如果没有合适 cluster，则创建新 cluster
   - 每个 assignment 需要 confidence 和 reasons

5. 实现 GraphBuilder：
   - src/readweave/weave/graph_builder.py
   - 根据 Article、EntityGraph、GraphPlacementResult 更新 graph
   - 写入 article、concept、topic、entity、cluster、note 节点和边

6. 实现 ReadStatusOverlay：
   - src/readweave/weave/read_overlay.py
   - 给定 cluster_id，读取 graph + repository
   - 返回该 cluster 中 unread / reading / read / generated notes 的分组

7. 不要引入 Neo4j。
8. 不要引入社区发现算法或复杂聚类算法。
9. 不要把 unread 作为 cluster assignment 的主要依据。

10. 测试：
   - 新文章 concepts 命中已有 cluster 时，归入已有 cluster。
   - 新文章与某已归类文章相似时，继承其 cluster。
   - 没有合适 cluster 时创建新 cluster。
   - read-status overlay 能区分 unread / read / generated notes。
   - graph.json 能保存和重新加载。
   - GraphStore adapter 之外不直接 import networkx。

完成后运行：
- uv run ruff format .
- uv run ruff check .
- uv run mypy src/
- uv run pytest

输出：
- cluster assignment 规则说明
- graph schema 摘要
- overlay 行为说明
```

---

# Phase 8 — Article Note、Cluster Page、Concept Page 渲染

```text
请实现 Obsidian vault 写入层。目标是生成三类 Markdown 页面：
1. 文章笔记 article note
2. 知识簇页面 cluster page
3. 概念页面 concept page

要求：

1. 文件结构：
   - vault/wiki/articles/{article_slug}.md
   - vault/wiki/clusters/{cluster_slug}.md
   - vault/wiki/concepts/{concept_slug}.md
   - vault/wiki/index.md
   - vault/wiki/log.md

2. 实现 ArticleNoteRenderer：
   - src/readweave/notes/article_renderer.py
   - 输入 Article、NoteData、GraphPlacementResult
   - 输出 Markdown string
   - 必须包含 YAML frontmatter：
     - id
     - title
     - canonical_url
     - original_url
     - account
     - author
     - publish_date
     - captured_at
     - status
     - clusters
     - topics
     - concepts
     - entities
   - 正文包含：
     - Summary
     - Key Points
     - Concepts
     - Why It Matters
     - Knowledge Cluster Placement
     - Questions to Explore
     - Source

3. 实现 ClusterPageRenderer：
   - src/readweave/notes/cluster_renderer.py
   - 输入 KnowledgeCluster、ReadStatusOverlay、相关 concept/note/article 数据
   - 输出 Markdown
   - 页面必须清晰区分：
     - Unread Articles
     - Reading Articles
     - Read Articles
     - Generated Notes
     - Core Concepts
     - Related Concepts
   - unread/read 可以用文本标记：
     - 🟡 unread
     - 🔵 reading
     - ✅ read
     - 📝 generated note

4. 实现 ConceptPageRenderer：
   - src/readweave/notes/concept_renderer.py
   - 输入 concept 节点及相关文章
   - 输出简单概念页
   - 不需要复杂综合，只要 MVP 可用

5. 实现 VaultWriter：
   - src/readweave/notes/vault_writer.py
   - write_raw_source 已在前面实现时可复用
   - write_article_note
   - write_cluster_page
   - write_concept_page
   - regenerate_index
   - append_log
   - verify_wikilinks

6. index.md：
   - 每次 ingest 后重新生成
   - 包含 clusters、recent articles、unread counts
   - 不要 append 造成重复

7. log.md：
   - append-only
   - 每次 ingest 写入 timestamp、article_id、url、note_path、assigned_clusters

8. wikilinks：
   - 文章页链接到 cluster/concept 页面
   - cluster 页链接到 article/concept 页面
   - 概念页链接到 article/cluster 页面
   - VaultWriter 写入前检查链接目标是否存在，必要时先创建 stub concept page

9. 测试：
   - 使用 tmp_path 作为 vault。
   - 测试文章页生成。
   - 测试 cluster 页区分 unread/read。
   - 测试 index.md 重新生成而不是追加。
   - 测试 log.md 追加。
   - 测试 wikilink 目标存在。

完成后运行：
- uv run ruff format .
- uv run ruff check .
- uv run mypy src/
- uv run pytest

输出：
- vault 文件结构示例
- 生成的 Markdown 示例片段
- 测试结果
```

---

# Phase 9 — IngestPipeline 串联完整 MVP

```text
请实现完整 IngestPipeline，把之前所有模块串成一个可运行的 MVP。

核心流程必须是：

1. canonicalize_url
2. 通过 repository 检查是否重复 URL
3. Fetcher.fetch
4. ArticleExtractor.extract
5. 保存 raw source，write-once
6. ArticleRepository.upsert，状态 fetched
7. Summarizer.summarize，状态 noted
8. EntityExtractor.extract
9. Embedder.embed
10. VectorIndex.upsert
11. VectorSimilarity.query，获取相似候选
12. ClusterAssigner.assign，完成 knowledge cluster placement
13. GraphBuilder.upsert，更新 graph.json
14. 更新状态 indexed / unread
15. ArticleNoteRenderer 生成 article note
16. ClusterPageRenderer 更新相关 cluster pages
17. ConceptPageRenderer 更新相关 concept pages
18. VaultWriter.regenerate_index
19. VaultWriter.append_log
20. 返回 IngestResult

要求：

1. IngestPipeline 只做 orchestration，不放复杂业务逻辑。
2. 每一步失败时：
   - repository.mark_failed(article_id, failed_step, last_error)
   - 不删除已有 raw/note/index/graph
   - 抛出明确异常
3. 重复 URL：
   - 如果已经完整 processed，直接返回已有 article 和 clusters
   - 如果 failed，允许 retry
   - 如果 raw 已存在，不覆盖 raw
4. IngestResult 模型包含：
   - article_id
   - status
   - article_note_path
   - assigned_clusters
   - cluster_page_paths
   - concept_page_paths
   - graph_path
   - is_duplicate
5. 不要引入后台队列。
6. 不要引入 LangGraph。

测试：
1. tests/test_e2e.py 使用：
   - fixture HTML
   - FakeFetcher
   - FakeLLMClient
   - FakeEmbedder
   - FakeVectorIndex 或临时 Chroma
   - 临时 SQLite
   - 临时 vault
2. E2E 断言：
   - raw html 存在
   - article note 存在
   - cluster page 存在
   - concept page 至少一个存在
   - index.md 更新
   - log.md 追加
   - graph.json 存在
   - repository 中文章状态为 unread
   - 重复 ingest 不创建重复文章

完成后运行：
- uv run ruff format .
- uv run ruff check .
- uv run mypy src/
- uv run pytest

输出：
- 完整 pipeline 数据流
- E2E 测试结果
- 还有哪些真实 adapter 未接入
```

---

# Phase 10 — API 与 CLI

```text
请实现 API 和 CLI，使 MVP 可以被本地调用。

API 要求：

1. POST /ingest
   输入：
   {
     "url": "https://mp.weixin.qq.com/s/..."
   }

   输出：
   {
     "article_id": "...",
     "status": "unread",
     "article_note_path": "...",
     "assigned_clusters": [...],
     "cluster_page_paths": [...],
     "is_duplicate": false
   }

2. GET /articles
   query:
   - status 可选
   - cluster_id 可选
   返回文章列表

3. PATCH /articles/{id}/status
   支持：
   - unread
   - reading
   - read
   - archived
   注意：只有这个接口可以显式把文章改成 read。

4. GET /clusters
   返回所有 knowledge clusters：
   - id
   - name
   - summary
   - unread_count
   - reading_count
   - read_count
   - article_count

5. GET /clusters/{id}
   返回：
   - cluster metadata
   - read-status overlay
   - article links
   - concept links
   - cluster page path

6. GET /graph/article/{id}
   返回该文章在图谱中的位置：
   - assigned clusters
   - concepts
   - entities
   - related articles
   - graph neighbors

7. GET /related/{id}
   可选兼容接口：
   - 只返回 related candidates
   - 文档里说明它不是核心产品目标

CLI 要求：

1. readweave ingest <url>
2. readweave articles --status unread
3. readweave clusters
4. readweave mark-read <article_id>
5. readweave graph <article_id>

测试：
- 使用 FastAPI TestClient。
- 使用 fake pipeline。
- API 测试不调用真实网络、真实 LLM。
- CLI 测试可以只测 parser 和 service call。

完成后运行：
- uv run ruff format .
- uv run ruff check .
- uv run mypy src/
- uv run pytest

输出：
- API endpoint 列表
- CLI 命令列表
- 使用示例
```

---

# Phase 11 — 真实 Adapter 接入与本地运行验证

```text
请接入真实 adapter，使 ReadWeave 可以处理真实微信公众号文章 URL。

要求：

1. 接入真实 TrafilaturaFetcher。
2. 接入 PlaywrightFetcher fallback，但 Playwright 可以作为 optional dependency。
3. 接入 QwenClient。
4. 接入 StEmbedder。
5. 接入 ChromaIndex。
6. 接入 NetworkxGraph。
7. 在 api/app.py 中集中 wiring。
8. 所有配置来自 Settings，不允许硬编码 API key、模型名和路径。
9. .env.example 包含所有必要环境变量。
10. README.md 增加本地运行步骤。

运行命令应包括：
- uv sync
- uv run playwright install chromium
- cp .env.example .env
- uv run uvicorn readweave.api.app:app --reload
- uv run readweave ingest "https://mp.weixin.qq.com/s/..."

注意：
1. 测试仍然必须使用 fake adapter，不允许单元测试真实联网。
2. 可以增加一个 scripts/smoke_real_ingest.py 作为手动验证脚本，但不要放进默认 pytest。
3. 如果真实微信公众号 URL 需要登录或 cookie，必须 graceful error，不要做个人微信登录或 cookie 管理。

完成后运行：
- uv run ruff format .
- uv run ruff check .
- uv run mypy src/
- uv run pytest

输出：
- 真实运行步骤
- 手动 smoke test 说明
- 可能失败原因和错误处理方式
```

---

# Phase 12 — Hardening、Wiki Lint 与项目收尾

```text
请对 ReadWeave MVP 做可靠性、文档和质量收尾。

要求：

1. 错误处理：
   - FetchError
   - LLMOutputError
   - VectorIndexError
   - GraphStoreError
   - VaultWriteError
   - RepositoryError
   - 所有错误都要有清晰 message，不要裸 except 后静默

2. 日志：
   - 使用 stdlib logging
   - 每次 ingest 记录 article_id、step、status
   - 不要记录 API key
   - DEBUG 可以记录 LLM raw response，但默认 INFO 不显示

3. Wiki Lint：
   - readweave lint-vault
   - 检查 broken wikilinks
   - 检查 orphan article notes
   - 检查 index 是否可重新生成
   - 检查 graph 中 article 节点是否有对应 note 文件

4. 文档：
   - README.md
   - docs/USAGE.md
   - docs/DEVELOPMENT.md
   - docs/API.md
   - 更新 docs/ROADMAP.md 已完成项
   - 如果过程中做了设计取舍，更新 docs/DECISIONS.md

5. 测试：
   - 覆盖率目标 >= 80%，至少 ingest/weave/notes/store 达到较高覆盖
   - 单元测试不联网
   - E2E 使用 fake adapter

6. 代码质量：
   - 函数过长则重构
   - adapter 之外不得直接 import 外部服务库
   - notes/ 不得调用 LLM 或 vector
   - weave/ 不得直接写 vault
   - store/ 不得包含业务逻辑
   - api/app.py 是唯一 wiring 层

完成后运行：
- uv run ruff format .
- uv run ruff check .
- uv run mypy src/
- uv run pytest --cov=src/readweave --cov-report=term-missing

输出：
- MVP 完成度报告
- 主要功能清单
- 测试和覆盖率结果
- 仍未实现的 post-MVP 功能
```

---

# Phase 13 — 可选后续：轻量 Web UI

```text
只有在 MVP 已经稳定后，才执行本阶段。

请实现一个极简本地 Web UI，不要引入复杂前端框架。优先使用 FastAPI + Jinja2 或 htmx；如果 docs/DECISIONS.md 选择 Streamlit，也可以使用 Streamlit。

页面：

1. Home
   - 提交 URL
   - 最近 ingest 记录
   - 最近新增 cluster

2. Articles
   - 按 status 筛选
   - unread / reading / read / archived

3. Clusters
   - cluster 列表
   - unread_count / read_count / article_count

4. Cluster Detail
   - Cluster Summary
   - Core Concepts
   - Unread Articles
   - Reading Articles
   - Read Articles
   - Generated Notes

5. Article Detail
   - 显示 article note 内容
   - 显示 graph placement
   - mark as reading/read/archive

限制：
- 不要做登录。
- 不要做多用户。
- 不要做复杂图谱可视化。
- 不要引入 React/Next.js。
- UI 只是本地 triage 工具。

完成后运行：
- uv run ruff format .
- uv run ruff check .
- uv run mypy src/
- uv run pytest

输出：
- UI 页面列表
- 启动命令
- 截图说明或页面功能说明
```
