# Agent Nexus Architecture

## 1. Subsystems

| Area | Path | Responsibility |
|---|---|---|
| API | `backend/app/api` | FastAPI routes, JWT auth dependencies, SSE streaming |
| Agent | `backend/app/agents` | LangGraph graph, nodes, prompts, run/resume driver |
| MCP | `backend/app/mcp` | FastMCP client manager, tool catalog sync, the four MCP servers |
| RAG | `backend/app/rag` | Ingestion (load → parse → clean → chunk → embed) and hybrid search |
| Security | `backend/app/security` | RBAC and risk policies, argument validation, approvals, JWT/bcrypt |
| Persistence | `backend/app/database` | Async SQLAlchemy models (Postgres + pgvector, or SQLite locally) |

---

## 2. The agent graph

```mermaid
flowchart TD
    START([start]) --> S[supervisor]
    S -->|knowledge / mixed| R[retrieval]
    S -->|tools / chat| A[agent]
    R --> A
    A -->|tool calls| G[guard]
    A -->|final answer| F[finalize]
    G -->|cleared calls| T[tools]
    G -.->|interrupt: approval| G
    T --> A
    F --> END([end])
```

| Node | What it does |
|---|---|
| `supervisor` | One LLM call that returns JSON `{intent, reasoning, plan}`. Intents are `knowledge`, `tools`, `mixed` and `chat`. If the call fails it falls back to `mixed`. |
| `retrieval` | Hybrid search over **the requesting user's** documents. Builds a context block of about 3000 tokens with numbered `[Source n]` passages. |
| `agent` | Gemini with tool calling. It is offered only the tools the user's role may use, with injected parameters (such as `user_id`) removed from the schemas. Once `AGENT_MAX_TOOL_ROUNDS` is reached it gets no tools and must answer. |
| `guard` | For each proposed call, in order: policy (role and risk) → the tool exists → JSON-schema validation and coercion → approval if the risk is MEDIUM or higher. Approval uses `interrupt()`. On resume it re-reads the decision from the database and checks the action hash. Verdicts are `run`, `denied`, `invalid` and `rejected`. |
| `tools` | Runs cleared calls through the MCP client, injects `user_id`, and returns one `ToolMessage` per call (including denials, so the model can explain them). Records `tool_executions` rows. |
| `finalize` | Keeps only citations that match retrieved passages; invented `[Source n]` references are dropped. |

The graph runs with a checkpointer: `AsyncSqliteSaver` locally, `AsyncPostgresSaver` in Docker. The thread id is the execution id. A run paused for approval therefore survives restarts and resumes with `Command(resume=...)` when someone decides.

`runner.py` turns graph updates into events (`start`, `step`, `approval_required`, `final`, `error`). `/chat/stream` sends them as SSE. It also persists `execution_events`, the execution status and the assistant message.

**LLM resilience:** every call has a timeout and uses `with_fallbacks()`, so if `LLM_MODEL` is overloaded or unavailable the run retries on `LLM_FALLBACK_MODEL`.

---

## 3. MCP servers

Four FastMCP servers. Locally, `MCP_TRANSPORT=inprocess` connects the FastMCP `Client` directly to each server object. Docker uses `MCP_TRANSPORT=http`, where each server is its own container serving streamable HTTP at `/mcp`. In both cases tools are discovered at startup and upserted into `mcp_servers` and `mcp_tools`.

| Server | Tools | Notes |
|---|---|---|
| knowledge | `search_knowledge`, `list_documents` | `user_id` is injected by the platform, never chosen by the model |
| data | `list_queries`, `query_database`, `get_analytics` | Read-only SQLite connection (`mode=ro`); only whitelisted query templates; at most 200 rows |
| document | `create_report`, `export_markdown`, `list_generated_files`, `get_generated_file` | Writes Markdown into `GENERATED_DIR`; file ids are validated (12 hex characters), so no path traversal |
| utility | `calculate`, `convert_units`, `calculate_statistics` | AST-based calculator, so no `eval` |

---

## 4. Retrieval

1. **Vector search.** On Postgres it uses pgvector cosine distance (`embedding <=> CAST(:q AS vector)`). On SQLite it uses NumPy cosine over the user's chunks.
2. **BM25** over the same user's chunks.
3. **Reciprocal Rank Fusion** of the two candidate lists.
4. **Cross-encoder rerank** (`ms-marco-MiniLM-L-6-v2`), which `RERANKER_ENABLED` turns on or off.

Embeddings come from `all-MiniLM-L6-v2` (384 dimensions, local CPU), or from `gemini-embedding-001` truncated to 384 dimensions (`EMBEDDING_PROVIDER=gemini`). The Gemini path has a cache keyed by a hash of the text and backs off on 429s. Local models are loaded at startup (`MODEL_WARMUP`), so the first chat doesn't pay for it.
