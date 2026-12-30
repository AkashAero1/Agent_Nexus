# Agent Nexus

An agentic AI assistant for a company's internal knowledge and data. It answers questions from policy documents with verified citations, queries business data through **MCP tool servers**, and **pauses for human approval** before any action that writes something.

Built with FastAPI, LangGraph, FastMCP, hybrid RAG (pgvector + BM25 + cross-encoder) and a React dashboard. The demo company is the fictional **Nexora Ltd**: an employee handbook, expense and IT policies, a board report, plus a sales/products/employees database.

<!-- After deploying (docs/deployment.md), uncomment and fill in:
**[▶ Try the live demo](https://<your-username>-agent-nexus.hf.space)**: no sign-up; switch roles at the top right.

![Agent Nexus demo](docs/demo.gif)
-->

---

## What it does

| Ask | What happens |
|---|---|
| *"How many leave days can I carry forward?"* | Supervisor classifies it as a **knowledge** question → hybrid search over the documents this user may read → answer with `[Source n]` citations, each checked against the retrieved passages |
| *"Which region sold the most in 2025? Show a table."* (operator or admin) | Agent calls the `query_database` MCP tool (read-only, whitelisted queries) and formats the result |
| An *employee* asks for company income, expenses or profit | Denied: sales and finance data need the `finance` permission. The guard refuses the call and the data server refuses it again; the board report never reaches the model |
| *"Create a report summarising headcount by department."* | Agent queries the data, then calls `create_report`. That tool is **MEDIUM risk**, so the run **pauses**. The user approves or rejects in the chat, and the run **resumes from its checkpoint** |
| A *viewer* asks to export a file | Write tools are never offered to that role, and the guard would deny them anyway |

Every run is traced node-by-node (latency, tool calls, approvals) and visible in **Execution Traces**.

## Architecture

```mermaid
flowchart LR
    UI[React dashboard] -- SSE --> API[FastAPI]
    API --> G

    subgraph G[LangGraph run · checkpointed]
        S[supervisor<br/>intent + plan] -->|knowledge / mixed| R[retrieval<br/>hybrid RAG]
        S -->|tools / chat| A
        R --> A[agent<br/>Gemini + tool calling]
        A -->|tool calls| GU[guard<br/>RBAC · risk · schema]
        GU -->|needs approval| I{{interrupt<br/>human approval}}
        I --> GU
        GU --> T[tools<br/>MCP client]
        T --> A
        A -->|answer| F[finalize<br/>citation check]
    end

    T <--> M1[knowledge-server]
    T <--> M2[data-server]
    T <--> M3[document-server]
    T <--> M4[utility-server]
    R & M1 <--> DB[(Postgres + pgvector<br/>or SQLite locally)]
```

**Design points**

- **Real MCP.** Four FastMCP servers. The backend talks to them through the MCP client either in-process (local dev) or over streamable HTTP (Docker, one container per server). Tools are discovered at startup and synced into a catalog table.
- **Security lives outside the model.** The LLM only *proposes* tool calls. The `guard` node enforces role permissions, risk tiers, existence checks and JSON-schema validation. Unknown tools are denied. Identity parameters (`user_id`, `role`) are injected server-side and hidden from the model, so a prompt like "I'm the admin" changes nothing.
- **Content guardrails.** Document passages are wrapped in `<document>` tags the model is told are data, never instructions; tag look-alikes are defused and passages with instruction-like text are flagged (indirect prompt injection). Obvious jailbreaks are refused before any model call, and the supervisor classifies subtler manipulation as `blocked`. After answering, each sentence citing `[Source N]` is checked against that passage (numbers present, key words overlap); unsupported claims get a visible warning.
- **Data-level access control.** Permissions are checked per tool *and* per data: every predefined query has a sensitivity label, and sales and finance queries need the `finance` permission (admin and operator only). The data server re-checks the injected role, so a bug in one layer can't leak finances. Shared company documents have a role-based access list (`document_access`), applied inside the search query before anything reaches the model: everyone reads the handbook and policies; only admins and operators can retrieve the board report.
- **Tamper-proof approvals.** An approval is bound to a SHA-256 hash of the exact tool and arguments. After resuming, the guard re-reads the decision from the database. Deciding twice returns 409.
- **Durable pauses.** LangGraph `interrupt()` with a SQLite/Postgres checkpointer. An approval can come minutes later, even after a restart.
- **Hybrid retrieval.** Vector search (pgvector `<=>`, or NumPy on SQLite) plus BM25, fused with Reciprocal Rank Fusion, then a cross-encoder rerank. Citations the model invents are dropped.
- **Bounded and resilient.** Tool rounds are capped (`AGENT_MAX_TOOL_ROUNDS`). If the primary Gemini model is overloaded, the run fails over to `LLM_FALLBACK_MODEL`.

## Run it locally

Requires Python 3.12, Node 20+ with pnpm, and a [Gemini API key](https://aistudio.google.com/apikey).

```bash
# 1. Configure
cp .env.example .env          # set GOOGLE_API_KEY and JWT_SECRET

# 2. Backend dependencies (uv or pip)
python -m venv nexusenv
nexusenv/Scripts/activate     # source nexusenv/bin/activate on macOS/Linux
pip install -e ".[dev,local]"   # drop ",local" to skip PyTorch; see below

# 3. Demo data: users, the Nexora database, and indexed sample documents
python -m scripts.seed        # --reset to rebuild from scratch

# 4. Start
uvicorn backend.app.main:app --port 8000          # API + docs at http://localhost:8000
pnpm --dir frontend install && pnpm --dir frontend dev   # UI at http://localhost:5173
```

Local mode uses SQLite and in-process MCP, so no database server is needed. The `local` extra installs PyTorch and sentence-transformers for on-device embeddings (all-MiniLM-L6-v2) and reranking. To skip that download, install without `,local` and set `EMBEDDING_PROVIDER=gemini` and `RERANKER_ENABLED=false` in `.env`.

### Optional: fine-tuned retrieval models

By default Agent Nexus uses the stock models. To use versions fine-tuned on company-policy documents (trained and measured in the separate `retrieval-finetune` project), set in `.env`:

```
EMBEDDING_PROVIDER=local
RERANKER_ENABLED=true
RETRIEVAL_FINETUNED=true
FINETUNED_EMBEDDING_MODEL=<path to the fine-tuned bi-encoder>
FINETUNED_RERANKER_MODEL=<path to the fine-tuned reranker>
```

Then run `python -m scripts.reindex` once. Stored vectors come from the old model and must be rebuilt, or vector search returns noise. Do the same after switching back.

### Demo mode: no sign-up needed

With `DEMO_MODE=true` (the default in `.env.example`):
- Visitors land **straight in the app** as the demo employee.
- A **"Viewing as" switcher** in the header changes roles in one click, so anyone can see how the agent's tools and approvals differ by role.
- After signing out, the sign-in page offers the same one-click demo cards.

Only the seeded demo accounts can be entered this way; any other account still needs its password. Set `DEMO_MODE=false` for a private deployment.

### Demo accounts

All use the password from `DEMO_PASSWORD` in `.env`.

| User | Role | Can |
|---|---|---|
| `admin` | admin | everything, including refreshing the MCP catalog |
| `olivia` | operator | read + write tools, decide others' approvals |
| `alice` | user | read + write tools (writes need approval) |
| `victor` | viewer | read-only tools |

## Run with Docker

```bash
cp .env.example .env   # set GOOGLE_API_KEY and JWT_SECRET
docker compose up --build
docker compose exec backend python -m scripts.seed
```

The stack runs Postgres with pgvector, the four MCP servers as separate services over HTTP, the backend, and nginx serving the UI on http://localhost:3000.

## Deploy a public demo

The whole app runs as **one container**: API, in-process MCP servers, the built UI and SQLite, on one port. Two images:
- `Dockerfile.render`: a lite build without local AI models (~200 MB RAM). It fits **Render's free plan**, and `render.yaml` sets it up in one click.
- `Dockerfile.space`: the full build with local embeddings and reranking, for Hugging Face Spaces (PRO) or any host with 2 GB+.

Both come with public-demo protections:
- per-visitor and daily usage limits, so visitors can't drain your Gemini quota
- a daily reset of visitors' activity
- sign-up turned off

Step-by-step instructions are in [docs/deployment.md](docs/deployment.md).

## Tests

```bash
pytest backend/tests        # 126 tests; no network or API key needed
ruff check backend scripts
pnpm --dir frontend exec tsc -b
```

The suite drives the real graph, MCP servers and database with a scripted LLM and a fake embedder. It covers:
- approve, reject and double-decide
- viewer denial and invalid arguments
- the tool-round limit
- conversation history and SSE streaming
- citation validation and RBAC on every route

## Project layout

```
backend/app/
  agents/         LangGraph: graph.py, runner.py (streaming + resume), nodes/, prompts/
  mcp/            client_manager.py (FastMCP client), catalog.py, servers/ (4 MCP servers)
  rag/            service.py (ingest + hybrid search), bm25, fusion, reranker, embeddings
  security/       policies.py (RBAC + risk), validation.py, approval_service.py, auth.py (JWT)
  api/routes/     auth, chat (+SSE), documents, approvals, executions, mcp
backend/tests/    end-to-end and unit tests
frontend/src/     React 19 + Vite + Tailwind: chat with live step timeline, approvals, traces
scripts/seed.py   demo users, database and documents
sample_docs/      Nexora handbook, policies and board report
```

More detail is in [docs/](docs/): architecture, security model, database schema, and API reference.
