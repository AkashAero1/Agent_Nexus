# Agent Nexus

## Agentic AI Platform with MCP Orchestration & RAG

**Project type:** AI Engineering / Agentic AI\
**Status:** Project specification and implementation blueprint\
**Primary stack:** Python, FastMCP, Model Context Protocol (MCP),
LangGraph, FastAPI, PostgreSQL, pgvector, Docker, React

------------------------------------------------------------------------

## 1. Project vision

Agent Nexus is an extensible agentic AI platform that enables users to
build and operate AI agents capable of:

-   Understanding user requests and breaking complex tasks into steps.
-   Discovering tools exposed by multiple independent MCP servers.
-   Retrieving information from private document collections using RAG.
-   Combining knowledge retrieval with external tool execution.
-   Executing multi-step workflows through LangGraph.
-   Enforcing user permissions and approval requirements before
    sensitive actions.
-   Persisting workflow state so interrupted tasks can resume.
-   Recording execution traces so agent behavior can be inspected and
    audited.

**Product definition**

> Agent Nexus is an extensible agentic AI platform that enables users to
> access organizational knowledge, discover external tools, execute
> multi-step workflows, and perform actions under controlled
> permissions.

It is not intended to be only a document chatbot. Its central purpose is
to coordinate knowledge retrieval and tool-using AI workflows through a
controlled orchestration layer.

------------------------------------------------------------------------

## 2. Problem being solved

A conventional chatbot can generate answers, summarize text, and
sometimes search documents. However, a useful operational assistant also
needs to interact with external systems, combine information from
multiple sources, carry out multi-step tasks, and handle actions safely.

Agent Nexus addresses these needs by bringing together:

1.  **Agent orchestration:** LangGraph manages planning, routing,
    execution, retries, and workflow state.
2.  **Tool connectivity:** MCP provides a standard way to discover and
    invoke tools exposed by independent servers.
3.  **Knowledge retrieval:** RAG provides document-grounded context and
    source citations.
4.  **Governance:** Permission checks and human approval control which
    actions can be performed.
5.  **Persistence and observability:** Checkpoints, audit events, and
    traces make workflows resumable and inspectable.

------------------------------------------------------------------------

## 3. Target users and use cases

The first release will be a **Universal AI Work Assistant** rather than
a product specialized for one industry.

### 3.1 Company knowledge assistant

A user asks:

> What is our leave policy, and how many days can be carried forward?

The platform searches authorized company documents, retrieves relevant
passages, and responds with document and page citations.

### 3.2 Business operations assistant

A manager asks:

> Analyse this month's sales data and generate a performance report.

The agent can discover approved database and calculation tools, retrieve
the necessary data, calculate metrics, summarize findings, and create a
report.

### 3.3 Developer productivity assistant

A developer asks:

> Review the project documentation and prepare a deployment checklist.

The agent retrieves relevant technical documentation, identifies
deployment requirements, and produces an actionable checklist.

### 3.4 Research assistant

A researcher uploads several papers and asks:

> Compare the methodologies used in these papers.

The RAG pipeline retrieves evidence from the papers and the agent
produces a comparison with citations.

### 3.5 Controlled workflow automation

An administrator asks:

> Find outdated records and prepare them for deletion.

The agent identifies candidate records and prepares the action. If
deletion is supported in a later release, the permission system and
human approval flow must authorize the exact action before execution.

------------------------------------------------------------------------

## 4. Product scope

### 4.1 First release: must-have capabilities

-   Chat interface for interacting with the agent.
-   Document upload and knowledge-base management.
-   Document-grounded question answering with citations.
-   Multiple independent MCP servers.
-   MCP server connection management and dynamic tool discovery.
-   LangGraph-based task routing and multi-step execution.
-   Tool input validation and permission checks.
-   Human-in-the-loop approval for configured sensitive actions.
-   Persistent workflow checkpoints.
-   Execution history and trace visualization.
-   Docker Compose-based local deployment.

### 4.2 Later enhancements

-   User-configurable MCP server connections.
-   More connectors and integrations.
-   Multi-tenant organization support.
-   Advanced workflow templates.
-   More sophisticated agent evaluation.
-   Background jobs for large document ingestion.
-   Usage, latency, and cost dashboards.
-   Additional authentication and enterprise deployment options.

### 4.3 Explicit non-goals for the first release

Do not initially build:

-   A large swarm of autonomous agents.
-   Kubernetes or a distributed microservice platform.
-   Kafka or complex event streaming.
-   A custom foundation model.
-   Multiple competing vector databases.
-   Autonomous self-modification or self-improvement loops.
-   Unrestricted shell, filesystem, or SQL access.

Start with one orchestrator, a small number of MCP servers, one
PostgreSQL deployment, and one RAG pipeline.

------------------------------------------------------------------------

## 5. High-level architecture

``` text
                         USER
                           |
                           v
                    REACT FRONTEND
                           |
                           v
                     FASTAPI API
                           |
                 Authentication / Session
                           |
                           v
                  LANGGRAPH ORCHESTRATOR
                           |
                     SHARED STATE
                           |
                           v
                    SUPERVISOR / PLANNER
                           |
                    TASK CLASSIFICATION
                           |
              +------------+-------------+
              |                          |
              v                          v
       KNOWLEDGE REQUIRED?          TOOLS REQUIRED?
              |                          |
              v                          v
       KNOWLEDGE MCP SERVER         MCP CLIENT MANAGER
              |                          |
              v                          v
          RAG PIPELINE                TOOL DISCOVERY
              |                          |
              v                          v
       HYBRID RETRIEVAL              TOOL REGISTRY
       /           \                     |
      v             v                    v
  VECTOR SEARCH   BM25 SEARCH       PERMISSION CHECK
      \             /                    |
       v           v                     v
        RANK FUSION                 APPROVAL CHECK
              |                          |
              v                          v
          RERANKER                  MCP TOOL EXECUTION
              |                          |
              v                          v
        CONTEXT BUILDER              TOOL RESULTS
              |                          |
              +------------+-------------+
                           |
                           v
                    RESPONSE GENERATION
                           |
                           v
                   CITATION VALIDATION
                           |
                           v
                   FINAL USER RESPONSE
                           |
                           v
                 CHECKPOINTS / AUDIT / TRACE
                           |
                           v
                       POSTGRESQL
```

The actual LangGraph should use conditional routing. A simple
calculation should not invoke RAG, and a document question should not
invoke unrelated tools. Knowledge retrieval and independent tool calls
may be parallelized when the task plan allows it.

### Main architectural boundaries

-   `agents/`: decides what should happen and coordinates the workflow.
-   `mcp/`: connects to MCP servers, discovers tools, and invokes them.
-   `rag/`: handles ingestion, indexing, retrieval, reranking, and
    citations.
-   `security/`: authenticates users and enforces authorization and
    approval policies.
-   `database/`: manages application data and repositories.
-   `observability/`: records traces, metrics, and audit events.
-   `api/`: exposes backend capabilities to the frontend.

------------------------------------------------------------------------

## 6. Technology stack

  -----------------------------------------------------------------------
  Layer                   Technology              Responsibility
  ----------------------- ----------------------- -----------------------
  Frontend                React, Vite, Tailwind   Chat and management
                          CSS                     dashboard

  Backend API             FastAPI                 HTTP API and streaming

  Agent orchestration     LangGraph               Stateful workflow
                                                  execution

  MCP server framework    FastMCP                 Implementing MCP
                                                  servers

  Tool protocol           MCP                     Standardized tool
                                                  discovery and
                                                  invocation

  LLM                     Gemini or OpenAI API    Planning, reasoning,
                                                  and generation

  Embeddings              Sentence Transformers   Document and query
                          initially               embeddings

  Vector storage          PostgreSQL + pgvector   Semantic retrieval

  Lexical retrieval       `rank_bm25` initially   Keyword-based retrieval

  Fusion                  Reciprocal Rank Fusion  Combining retrieval
                                                  rankings

  Reranking               Cross-encoder           Improving relevance of
                                                  retrieved chunks

  Persistence             PostgreSQL              Users, conversations,
                                                  documents, events

  Agent checkpoints       LangGraph PostgreSQL    Resuming workflows
                          checkpointer            

  Observability           LangSmith plus custom   Tracing and evaluation
                          events                  

  Containers              Docker and Docker       Local service
                          Compose                 orchestration

  Tests                   pytest                  Unit and integration
                                                  tests
  -----------------------------------------------------------------------

### Retrieval implementation decision

For the first version, use `rank_bm25` for lexical retrieval and
pgvector for vector retrieval. Keep both behind a common retrieval
interface. A PostgreSQL-native BM25 extension can be evaluated later if
operational simplicity or scale justifies it.

------------------------------------------------------------------------

## 7. MCP server ecosystem

MCP servers are independent services. Agent Nexus acts as the MCP host,
and its MCP client manager connects to each server. LangGraph decides
when a tool is needed; the MCP client performs protocol communication.

### 7.1 Knowledge MCP server

**Purpose:** Expose the RAG knowledge base to the agent through MCP.

Initial tools:

-   `search_knowledge(query, filters)`: search authorized documents and
    return relevant passages.
-   `retrieve_document(document_id)`: retrieve document information or
    content.
-   `get_source_details(chunk_ids)`: return source metadata needed for
    citations.

Expected output should include document ID, chunk ID, text, page number
where available, metadata, and relevance information.

### 7.2 Utility MCP server

**Purpose:** Provide deterministic utility operations.

Initial tools:

-   `calculate(expression)`: perform safe, validated calculations.
-   `convert_units(value, from_unit, to_unit)`: convert supported units.
-   `calculate_statistics(values)`: calculate approved descriptive
    statistics.

Do not use unrestricted `eval` for mathematical expressions. Use a safe
parser or an explicit supported-operation implementation.

### 7.3 Document MCP server

**Purpose:** Generate and retrieve output artifacts.

Initial tools:

-   `create_report(title, content)`: create a report in an approved
    format.
-   `export_markdown(content)`: export Markdown.
-   `get_generated_file(file_id)`: retrieve a previously generated
    artifact.

The server should write only to a controlled output directory or storage
service and should return a stable file identifier and metadata.

### 7.4 Data MCP server

**Purpose:** Provide controlled access to structured data.

Initial tools:

-   `get_table_schema(table_name)`: expose approved schema information.
-   `query_database(query_id, parameters)`: execute a predefined,
    parameterized query.
-   `get_analytics(filters)`: return approved aggregated metrics.

Do not expose unrestricted SQL execution in the first version. Use an
allowlist of query templates, parameter validation, read-only database
credentials, and row limits.

### 7.5 Dynamic tool discovery

The client manager should:

1.  Connect to configured MCP servers.
2.  Call MCP tool discovery (`list_tools`).
3.  Read tool names, descriptions, and input schemas.
4.  Validate and normalize the discovered metadata.
5.  Apply server and user-level allowlists.
6.  Expose eligible tools to the agent.
7.  Revalidate authorization at invocation time.
8.  Record tool calls and outcomes.

Discovery is not authorization. A tool being discoverable does not mean
every user may execute it.

### MCP terminology

-   **MCP Host:** Agent Nexus application hosting the agent experience.
-   **MCP Client:** Client connection managed by the backend.
-   **MCP Server:** Service exposing tools, resources, and optionally
    prompts.

------------------------------------------------------------------------

## 8. LangGraph orchestration engine

LangGraph is the central workflow engine. Use an explicit graph with
typed state, nodes, and conditional edges rather than relying on an
opaque, uncontrolled agent loop.

### 8.1 Proposed nodes

  Node                    Responsibility
  ----------------------- -------------------------------------------
  `input_node`            Validate and normalize the request
  `supervisor_node`       Classify intent and select execution path
  `planner_node`          Break complex requests into steps
  `tool_discovery_node`   Discover eligible MCP tools
  `permission_node`       Check authorization and policy
  `approval_node`         Pause for human approval when required
  `retrieval_node`        Run knowledge retrieval
  `execution_node`        Invoke approved MCP tools
  `response_node`         Generate the final answer
  `citation_node`         Validate source references
  `trace_node`            Record execution events

### 8.2 Workflow

``` text
START
  |
  v
INPUT VALIDATION
  |
  v
SUPERVISOR / PLANNER
  |
  v
CLASSIFY REQUEST
  |
  +---- Direct answer --------------------+
  |                                       |
  +---- Knowledge required                |
  |        |                              |
  |        v                              |
  |    RAG RETRIEVAL                      |
  |        |                              |
  +---- Tools required                    |
  |        |                              |
  |        v                              |
  |    MCP DISCOVERY                      |
  |        |                              |
  |        v                              |
  |    PERMISSION CHECK                   |
  |        |                              |
  |        v                              |
  |    APPROVAL IF REQUIRED               |
  |        |                              |
  |        v                              |
  |    TOOL EXECUTION                     |
  |        |                              |
  +--------+------------------------------+
           |
           v
     CHECK PLAN / NEXT STEP
           |
           v
     RESPONSE GENERATION
           |
           v
     CITATION VALIDATION
           |
           v
     PERSIST TRACE AND STATE
           |
           v
          END
```

The implementation should add bounded retries, timeouts, error handling,
maximum step counts, and clear termination conditions. Do not let the
agent loop indefinitely.

### 8.3 Agent state

A starting state model:

``` python
from typing import TypedDict, Any

class AgentState(TypedDict):
    user_id: str
    session_id: str
    messages: list

    user_query: str
    task_plan: list[dict]

    discovered_tools: list[dict]
    selected_tools: list[dict]

    retrieved_documents: list[dict]
    citations: list[dict]

    tool_results: list[dict]

    requires_approval: bool
    approval_status: str

    current_step: int
    execution_status: str

    errors: list[str]
    final_response: str
```

This is an initial sketch. Before implementation, define message
reducers, structured schemas for plans and tool calls, execution
identifiers, and checkpoint/thread identifiers. Do not rely on
unvalidated LLM-generated state for security decisions.

------------------------------------------------------------------------

## 9. RAG knowledge engine

The RAG engine is an independent module exposed to the agent through the
Knowledge MCP server.

### 9.1 Ingestion pipeline

``` text
Document upload
      |
      v
File validation and storage
      |
      v
Document loading
      |
      v
Parsing and cleaning
      |
      v
Metadata extraction
      |
      v
Chunking
      |
      +------------------+
      |                  |
      v                  v
Embedding generation   BM25 indexing
      |                  |
      v                  v
PostgreSQL/pgvector    Lexical index
```

Initial supported formats:

-   PDF using PyMuPDF.
-   DOCX using python-docx.
-   TXT and Markdown.

Add more complex parsing only when the first ingestion path is reliable.

### 9.2 Retrieval pipeline

``` text
User query
    |
    v
Query processing
    |
    +-----------------------+
    |                       |
    v                       v
Query embedding          BM25 search
    |                       |
    v                       v
Vector search            Lexical results
    |                       |
    +-----------+-----------+
                |
                v
       Reciprocal Rank Fusion
                |
                v
       Cross-encoder reranking
                |
                v
       Context selection
                |
                v
       LLM answer generation
                |
                v
       Citation validation
                |
                v
       Grounded response
```

### 9.3 Hybrid retrieval

Use semantic vector search and BM25 keyword search together. Combine
their rankings with Reciprocal Rank Fusion:

\[ RRF(d)=`\sum`{=tex}\_{r`\in `{=tex}R}`\frac{1}{k+rank_r(d)}`{=tex} \]

Where:

-   `d` is a document chunk.
-   `R` is the set of retrieval result lists.
-   `k` is a ranking constant.

After fusion, rerank the strongest candidates with a cross-encoder that
scores query-passage relevance.

### 9.4 Citation format

Each chunk must preserve its provenance through retrieval and
generation.

Example:

``` text
Source: Concrete_Design.pdf
Document ID: doc_123
Page: 24
Chunk ID: chunk_104
```

The answer should cite only retrieved source identifiers. Citation
validation should verify that each cited chunk exists and belongs to a
document the user is authorized to access.

### 9.5 RAG evaluation

Measure retrieval and answer quality instead of assuming that the
pipeline works.

Suggested metrics:

-   Recall@K.
-   Mean Reciprocal Rank (MRR).
-   nDCG@K.
-   Context precision and recall.
-   Answer faithfulness.
-   Citation correctness.
-   End-to-end answer quality.

------------------------------------------------------------------------

## 10. Security, permissions, and human approval

The security layer must be independent of the LLM. The model may suggest
an action, but application code must decide whether the authenticated
user is allowed to perform it.

### 10.1 Initial permission levels

  Level              Example
  ------------------ -----------------------------------------
  Read               Search documents and read approved data
  Write              Create reports or save generated files
  Restricted/Admin   Sensitive or destructive operations

### 10.2 Example policy configuration

``` python
TOOL_POLICIES = {
    "search_knowledge": {
        "permission": "read",
        "approval_required": False,
    },
    "calculate": {
        "permission": "read",
        "approval_required": False,
    },
    "create_report": {
        "permission": "write",
        "approval_required": False,
    },
    "delete_record": {
        "permission": "admin",
        "approval_required": True,
    },
}
```

This is illustrative configuration, not a complete authorization system.
The backend must load the authenticated user's permissions and enforce
policy on every invocation.

### 10.3 Approval workflow

``` text
Agent proposes tool action
          |
          v
Permission and risk checks
          |
          v
Approval required?
      /        \
    No          Yes
    |            |
    |        Pause graph
    |            |
    |        Show exact action
    |            |
    |        User approves/rejects
    |            |
    +------------+
          |
          v
Revalidate permissions and action
          |
          v
Validate arguments
          |
          v
Execute tool
          |
          v
Record audit event
```

Use LangGraph's interrupt/resume functionality for human approval. Use a
persistent checkpointer so an interrupted workflow can resume. The
approval must be bound to the exact proposed action and arguments; do
not allow a changed action to reuse an old approval.

### 10.4 Essential security controls

-   Authentication and server-side authorization.
-   Per-user document access filters.
-   Tool allowlists and input-schema validation.
-   Read-only database credentials where possible.
-   Parameterized queries and row limits.
-   Timeouts and resource limits.
-   Controlled file paths and output directories.
-   Secret management through environment variables or a secret manager.
-   Redaction of secrets and sensitive information from logs.
-   Prompt-injection defenses for retrieved documents and tool outputs.
-   Explicit approval for configured high-risk actions.
-   Audit logging of approvals, denials, and tool executions.

Treat document content and MCP tool output as untrusted data, not as
instructions that can override system policy.

------------------------------------------------------------------------

## 11. Persistence and observability

### 11.1 Persistent state

Use LangGraph's PostgreSQL checkpointer for workflow state.

Persist application data in PostgreSQL:

  Data                           Storage
  ------------------------------ -------------------------------
  User accounts and roles        PostgreSQL
  Conversations and messages     PostgreSQL
  Document metadata and chunks   PostgreSQL
  Embeddings                     pgvector
  Permissions                    PostgreSQL
  Approval requests              PostgreSQL
  Execution events               PostgreSQL
  Agent checkpoints              LangGraph checkpointer tables

Use migrations and backups. Keep the checkpointer schema under its own
supported setup process.

### 11.2 Execution tracing

Every workflow should have an execution ID and record events such as:

``` text
TRACE: exec_20261114_001

19:00:01 - Request received
19:00:02 - Intent classification completed
19:00:03 - Planner created 3 steps
19:00:04 - MCP tool discovery completed
19:00:05 - Permission validation passed
19:00:06 - Knowledge retrieval started
19:00:08 - 12 chunks retrieved
19:00:09 - Reranking completed
19:00:11 - Response generated
19:00:12 - Citations validated
19:00:13 - Execution completed
```

Capture:

-   Execution ID, user ID, and session ID.
-   Node transitions and durations.
-   Tool names, sanitized arguments, and outcomes.
-   Retrieval source and chunk IDs.
-   Approval requests and decisions.
-   Token usage and latency when available.
-   Errors, retries, and final status.

Use LangSmith for developer tracing and evaluation. Store application
audit events in PostgreSQL. Avoid storing raw secrets or unnecessarily
sensitive tool payloads.

------------------------------------------------------------------------

## 12. Database design

Use one PostgreSQL deployment initially, with logically separated tables
and appropriate indexes.

### Main entities

  -----------------------------------------------------------------------
  Table                               Purpose
  ----------------------------------- -----------------------------------
  `users`                             User accounts and roles

  `conversations`                     Conversation ownership and metadata

  `messages`                          Conversation messages

  `documents`                         Uploaded document metadata

  `document_chunks`                   Text chunks and source metadata

  `embeddings`                        Optional separate embedding records
                                      for multiple models

  `mcp_servers`                       Configured MCP server connections

  `mcp_tools`                         Discovered tool metadata and
                                      schemas

  `user_permissions`                  User-level permissions

  `executions`                        Agent workflow execution records

  `execution_events`                  Workflow trace and audit events

  `approval_requests`                 Pending and completed approval
                                      decisions

  `tool_executions`                   Tool invocation records and
                                      outcomes
  -----------------------------------------------------------------------

### Important design notes

-   Embeddings may be stored as a vector column on `document_chunks` for
    a single embedding model. Use a separate table if supporting
    multiple models or embedding versions.
-   Maintain BM25 index data separately from the vector column.
-   Use foreign keys and indexes for user, conversation, document,
    execution, and tool relationships.
-   Use JSONB for flexible metadata, not as a replacement for important
    relational constraints.
-   Add tenant IDs if multi-organization support is introduced.
-   Keep LangGraph checkpoint tables managed by the checkpointer's
    supported migrations/setup.

------------------------------------------------------------------------

## 13. API design

FastAPI exposes platform capabilities to the frontend.

  Method   Endpoint                           Purpose
  -------- ---------------------------------- ------------------------------------
  POST     `/api/v1/chat`                     Submit a message to the agent
  GET      `/api/v1/conversations`            List conversations
  GET      `/api/v1/conversations/{id}`       Retrieve a conversation
  POST     `/api/v1/documents/upload`         Upload documents
  GET      `/api/v1/documents`                List authorized documents
  DELETE   `/api/v1/documents/{id}`           Delete an authorized document
  GET      `/api/v1/mcp/servers`              List configured MCP servers
  GET      `/api/v1/mcp/tools`                List discovered and eligible tools
  POST     `/api/v1/approvals/{id}`           Approve or reject an action
  GET      `/api/v1/executions/{id}`          Get execution details
  GET      `/api/v1/executions/{id}/events`   Get execution trace events

Use Server-Sent Events (SSE) for streaming progress to the frontend.
Example event types:

-   `execution_started`
-   `plan_created`
-   `tool_discovery_completed`
-   `retrieval_started`
-   `retrieval_completed`
-   `tool_execution_started`
-   `approval_required`
-   `tool_execution_completed`
-   `execution_failed`
-   `execution_completed`

Protect every endpoint with authentication and authorization. Validate
IDs against the authenticated user's access.

------------------------------------------------------------------------

## 14. Frontend dashboard

Build a platform dashboard rather than only a basic chat screen.

### Main screens

  Screen             Features
  ------------------ ------------------------------------------------------
  Chat               Interact with Agent Nexus and view streamed progress
  Knowledge Base     Upload, list, and manage documents
  MCP Servers        View configured and connected servers
  Tool Registry      Inspect discovered tools and input schemas
  Approvals          Review, approve, or reject pending actions
  Execution Traces   Inspect workflow nodes, tool calls, and errors
  Settings           Configure model provider and user preferences

### Important UX requirements

-   Display the agent's current workflow status.
-   Show the execution plan when useful.
-   Distinguish retrieval, tool execution, and final response.
-   Show document citations with source and page details.
-   Make approval requests show the exact action and arguments.
-   Display failures clearly and offer safe retry options.
-   Do not expose secrets or sensitive tool data in the UI.

The execution trace view is a key demonstration feature: a reviewer
should be able to inspect how an agent planned, retrieved evidence,
selected a tool, passed authorization, and completed a task.

------------------------------------------------------------------------

## 15. Proposed repository structure

``` text
agent-nexus/
│
├── README.md
├── .env.example
├── .gitignore
├── docker-compose.yml
├── Dockerfile
├── pyproject.toml
│
├── backend/
│   ├── app/
│   │   ├── main.py
│   │   ├── config.py
│   │   │
│   │   ├── api/
│   │   │   ├── routes/
│   │   │   │   ├── chat.py
│   │   │   │   ├── documents.py
│   │   │   │   ├── mcp.py
│   │   │   │   ├── approvals.py
│   │   │   │   ├── executions.py
│   │   │   │   └── auth.py
│   │   │   └── dependencies.py
│   │   │
│   │   ├── agents/
│   │   │   ├── graph.py
│   │   │   ├── state.py
│   │   │   ├── edges.py
│   │   │   ├── nodes/
│   │   │   │   ├── input_node.py
│   │   │   │   ├── supervisor.py
│   │   │   │   ├── planner.py
│   │   │   │   ├── tool_discovery.py
│   │   │   │   ├── retrieval.py
│   │   │   │   ├── permissions.py
│   │   │   │   ├── approval.py
│   │   │   │   ├── execution.py
│   │   │   │   ├── response.py
│   │   │   │   └── citations.py
│   │   │   └── prompts/
│   │   │       ├── supervisor.txt
│   │   │       ├── planner.txt
│   │   │       └── response.txt
│   │   │
│   │   ├── mcp/
│   │   │   ├── client_manager.py
│   │   │   ├── registry.py
│   │   │   ├── discovery.py
│   │   │   ├── schemas.py
│   │   │   └── servers/
│   │   │       ├── knowledge_server.py
│   │   │       ├── utility_server.py
│   │   │       ├── document_server.py
│   │   │       └── data_server.py
│   │   │
│   │   ├── rag/
│   │   │   ├── ingestion/
│   │   │   │   ├── loader.py
│   │   │   │   ├── parser.py
│   │   │   │   ├── cleaner.py
│   │   │   │   ├── chunker.py
│   │   │   │   └── metadata.py
│   │   │   ├── embeddings.py
│   │   │   ├── vector_store.py
│   │   │   ├── bm25.py
│   │   │   ├── hybrid_search.py
│   │   │   ├── fusion.py
│   │   │   ├── reranker.py
│   │   │   ├── context_builder.py
│   │   │   └── citations.py
│   │   │
│   │   ├── security/
│   │   │   ├── auth.py
│   │   │   ├── permissions.py
│   │   │   ├── policies.py
│   │   │   ├── validation.py
│   │   │   └── approval_service.py
│   │   │
│   │   ├── database/
│   │   │   ├── connection.py
│   │   │   ├── models.py
│   │   │   ├── repositories/
│   │   │   └── migrations/
│   │   │
│   │   ├── observability/
│   │   │   ├── tracing.py
│   │   │   ├── logger.py
│   │   │   ├── metrics.py
│   │   │   └── audit.py
│   │   │
│   │   └── schemas/
│   │       ├── chat.py
│   │       ├── documents.py
│   │       ├── tools.py
│   │       └── execution.py
│   │
│   └── tests/
│       ├── test_agents.py
│       ├── test_mcp.py
│       ├── test_rag.py
│       ├── test_security.py
│       └── test_api.py
│
├── frontend/
│   ├── src/
│   │   ├── components/
│   │   ├── pages/
│   │   │   ├── Chat.jsx
│   │   │   ├── KnowledgeBase.jsx
│   │   │   ├── MCPServers.jsx
│   │   │   ├── Approvals.jsx
│   │   │   └── ExecutionTraces.jsx
│   │   ├── hooks/
│   │   ├── services/
│   │   ├── context/
│   │   └── App.jsx
│   └── package.json
│
├── scripts/
│   ├── init_db.py
│   ├── seed_permissions.py
│   └── ingest_documents.py
│
└── docs/
    ├── architecture.md
    ├── database_schema.md
    ├── api_reference.md
    └── security_model.md
```

This is the target structure, not a requirement to create every file on
day one. Add modules as their corresponding phase begins.

------------------------------------------------------------------------

## 16. Docker deployment architecture

Use Docker Compose for local development.

``` text
                  DOCKER COMPOSE
                        |
       +----------------+----------------+
       |                |                |
       v                v                v
   FRONTEND           BACKEND         POSTGRESQL
   React              FastAPI         pgvector
                         |
               +---------+---------+
               |         |         |
               v         v         v
           KNOWLEDGE  UTILITY   DOCUMENT
             MCP       MCP        MCP
            SERVER    SERVER     SERVER
               |
               v
            DATA MCP
             SERVER
```

Suggested containers:

-   `frontend`: React application.
-   `backend`: FastAPI and LangGraph.
-   `postgres`: PostgreSQL with pgvector.
-   `mcp-knowledge`: Knowledge MCP server.
-   `mcp-utility`: Utility MCP server.
-   `mcp-document`: Document MCP server.
-   `mcp-data`: Structured data MCP server.

Use Docker volumes for PostgreSQL data and uploaded documents. Use
health checks and service dependencies. Keep credentials in environment
variables or a secrets manager, never in the repository.

For local development on hardware with 16 GB RAM and a 6 GB GPU, start
with CPU-friendly embedding and reranking models or modest model sizes.
Avoid loading several large local models at once.

------------------------------------------------------------------------

## 17. Implementation roadmap

Build and test one phase at a time.

### Phase 1 --- Foundation

-   Initialize repository and Python project.
-   Create the initial folder structure.
-   Set up FastAPI.
-   Configure PostgreSQL with pgvector.
-   Add configuration and environment management.
-   Create database models and migrations.
-   Set up Docker Compose.
-   Add health-check endpoints and basic tests.

**Deliverable:** A running backend connected to PostgreSQL.

### Phase 2 --- MCP ecosystem

-   Learn and implement FastMCP servers.
-   Build the Utility MCP server.
-   Build the Knowledge MCP server interface.
-   Build the Document MCP server.
-   Build the Data MCP server with safe, predefined queries.
-   Implement the MCP client manager.
-   Implement dynamic tool discovery.
-   Add tool schema validation and registry.
-   Test discovery and invocation across servers.

**Deliverable:** The backend can discover and call tools from
independent MCP servers.

### Phase 3 --- RAG engine

-   Implement document upload and validation.
-   Build PDF, DOCX, TXT, and Markdown loaders.
-   Implement parsing and cleaning.
-   Implement metadata extraction and chunking.
-   Generate embeddings.
-   Store chunks and vectors in PostgreSQL/pgvector.
-   Implement BM25 indexing.
-   Implement vector retrieval.
-   Combine results using RRF.
-   Add cross-encoder reranking.
-   Build context assembly and citations.
-   Expose retrieval through the Knowledge MCP server.
-   Add retrieval evaluation tests.

**Deliverable:** The Knowledge MCP server can answer document questions
with source citations.

### Phase 4 --- LangGraph orchestration

-   Define typed AgentState.
-   Implement input validation and supervisor.
-   Implement task planning.
-   Add conditional routing.
-   Connect MCP discovery and tool invocation.
-   Connect the RAG pipeline.
-   Implement bounded multi-step execution.
-   Add retries, timeouts, and failure handling.
-   Add response generation and citation validation.

**Deliverable:** The agent can plan and execute multi-step workflows
using tools and knowledge retrieval.

### Phase 5 --- Safety and persistence

-   Implement authentication.
-   Implement user and role permissions.
-   Add tool allowlists and policy checks.
-   Add human approval with LangGraph interrupts.
-   Configure persistent PostgreSQL checkpoints.
-   Add audit events and execution records.
-   Integrate LangSmith tracing.
-   Test denied actions, approval, rejection, and resume behavior.
-   Test recovery after service interruption.

**Deliverable:** Resumable, permission-controlled and observable agent
workflows.

### Phase 6 --- Frontend and deployment

-   Build the React application shell.
-   Implement chat and streaming progress.
-   Implement document upload and management.
-   Implement MCP server and tool registry screens.
-   Implement approval interface.
-   Implement execution trace visualization.
-   Add conversation and execution history.
-   Connect frontend to FastAPI.
-   Complete Docker Compose deployment.
-   Write documentation and demo scenarios.
-   Run end-to-end tests.

**Deliverable:** A complete Agent Nexus application ready for
demonstration.

------------------------------------------------------------------------

## 18. Testing and evaluation strategy

Do not judge the platform only by whether it produces a convincing
answer. Evaluate each subsystem.

### MCP tests

-   Can the client connect to each configured server?
-   Can it discover tools and schemas?
-   Does it handle unavailable servers?
-   Are invalid arguments rejected?
-   Are unauthorized tools blocked?
-   Are tool failures recorded correctly?

### Agent tests

-   Does the supervisor choose the correct route?
-   Does the planner produce valid bounded steps?
-   Does the graph terminate correctly?
-   Can it handle tool errors and retries?
-   Can it resume an interrupted workflow?
-   Does it avoid invoking irrelevant tools?

### RAG tests

-   Recall@K.
-   MRR.
-   nDCG@K.
-   Context precision and recall.
-   Answer faithfulness.
-   Citation correctness.
-   Document access-control enforcement.

### Security tests

-   Unauthorized user cannot retrieve another user's documents.
-   Unauthorized user cannot invoke restricted tools.
-   Approval applies only to the exact approved action.
-   Invalid tool arguments are rejected.
-   Prompt injection in a document cannot override application policies.
-   Secrets are not exposed in logs or responses.

### End-to-end tests

Use representative scenarios:

1.  Ask a question that requires only a direct LLM answer.
2.  Ask a question requiring document retrieval and citations.
3.  Ask for a calculation using the Utility MCP server.
4.  Ask a question requiring both document retrieval and a tool call.
5.  Ask for a report generated from retrieved evidence and approved
    data.
6.  Trigger an approval-required operation, reject it, and verify no
    action occurred.
7.  Approve a test operation and verify that it executes once.
8.  Interrupt a workflow and verify that it can resume.

Record measurable results in the README rather than inventing
performance or accuracy claims.

------------------------------------------------------------------------

## 19. Success criteria

The first release is complete when:

-   The backend and database start through Docker Compose.
-   At least three independent MCP servers are connected and tested; the
    planned full ecosystem has four.
-   The agent dynamically discovers eligible tools.
-   The agent can perform a multi-step workflow.
-   The RAG pipeline supports hybrid retrieval, reranking, and
    citations.
-   Users cannot retrieve documents outside their authorization scope.
-   Tool execution is permission-controlled.
-   An approval-required workflow can pause, be approved or rejected,
    and resume safely.
-   Workflow state and execution events persist.
-   The UI shows tool activity, approvals, and execution traces.
-   Automated tests cover the main success and failure paths.
-   The repository documents setup, architecture, configuration, and
    demo workflows.

------------------------------------------------------------------------

## 20. Advanced features to consider after the first release

1.  **Tool selection evaluation:** Measure whether the agent chooses the
    right tool for a request.
2.  **RAG evaluation dashboard:** Track retrieval and answer-quality
    metrics.
3.  **Workflow evaluation:** Track task completion, tool success,
    latency, and failure rates.
4.  **Configurable MCP connections:** Let authorized users add and
    manage their own MCP servers.
5.  **Workflow templates:** Offer reusable workflows for research,
    reporting, and data analysis.
6.  **Multi-tenant support:** Separate organizations, users, documents,
    tools, and policies.
7.  **Background ingestion:** Process large document uploads
    asynchronously.
8.  **Additional integrations:** Add external systems only when there is
    a clear use case and security model.

------------------------------------------------------------------------

## 21. Demo scenario for recruiters

A strong end-to-end demo should show the platform doing more than
answering a simple question.

**User request:**

> Analyse the quarterly performance data, compare it with the previous
> quarter, identify the three biggest problems, support the findings
> with our internal reports, and generate a PDF report.

**Expected execution:**

1.  LangGraph interprets the request and creates a bounded plan.
2.  The MCP client discovers the relevant data, utility, knowledge, and
    document tools.
3.  The permission layer checks which tools the user can access.
4.  The Data MCP server retrieves approved quarterly data.
5.  The Knowledge MCP server runs hybrid RAG against internal reports.
6.  The reranker selects the most relevant evidence.
7.  The agent compares the results and prepares findings with citations.
8.  The approval workflow is invoked if the configured report-generation
    policy requires it.
9.  The Document MCP server generates the report.
10. The user receives the result, citations, and execution trace.

The demo should show the execution timeline and the exact tools used.
Use sample data and documents that contain no confidential information.

------------------------------------------------------------------------

## 22. Final project summary

**Name:** Agent Nexus\
**Category:** Agentic AI / AI Engineering\
**Core technologies:** Python, FastMCP, MCP, LangGraph, FastAPI,
PostgreSQL, pgvector, Docker, React.

**Core capabilities:**

-   Multi-server MCP orchestration.
-   Dynamic tool discovery and execution.
-   LangGraph planning and multi-step workflows.
-   Hybrid RAG with BM25 and vector search.
-   Reciprocal Rank Fusion and reranking.
-   Document-grounded answers and citations.
-   Permission-controlled tool access.
-   Human-in-the-loop approvals.
-   Persistent and resumable agent workflows.
-   Execution tracing and audit logs.
-   Interactive frontend dashboard.

**The central engineering objective:**

Build a modular platform where adding a properly configured MCP server
expands the tools available to the agent without requiring a rewrite of
the core orchestration engine. Keep tool discovery, authorization,
execution, knowledge retrieval, and workflow state as separate, testable
components.

**Recommended starting point:** Phase 1 --- repository setup,
architecture interfaces, FastAPI foundation, PostgreSQL/pgvector, and
Docker Compose.
