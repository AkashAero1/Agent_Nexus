# Agent Nexus REST API

Base URL: `http://localhost:8000/api/v1`. Interactive docs are at `http://localhost:8000/docs`.

Every endpoint except register, login and refresh needs `Authorization: Bearer <access_token>`.

## Auth: `/auth`

| Method | Path | Description |
|---|---|---|
| `POST` | `/auth/register` | Create an account (always role `user`) |
| `POST` | `/auth/login` | `{username_or_email, password}` → access and refresh tokens |
| `POST` | `/auth/refresh` | `{refresh_token}` → new token pair |
| `GET` | `/auth/me` | Current user |

## Chat

| Method | Path | Description |
|---|---|---|
| `POST` | `/chat` | `{message, conversation_id?}`. Runs the agent until it finishes or pauses, and returns the last event (`final`, `approval_required` or `error`) |
| `POST` | `/chat/stream` | Same, as Server-Sent Events: `start`, `step` (one per graph node), then `final`, `approval_required` or `error` |
| `GET` | `/conversations` | The user's conversations, without messages |
| `GET` | `/conversations/{id}` | One conversation with its messages |
| `DELETE` | `/conversations/{id}` | Delete a conversation |

## Approvals: `/approvals`

| Method | Path | Description |
|---|---|---|
| `GET` | `/approvals?status_filter=pending` | Users see their own; operators and admins see all |
| `POST` | `/approvals/{id}` | `{approved, reason?}`. Records the decision, resumes the paused run and returns `{approval, outcome}`. A second decision returns 409 |

## Documents: `/documents`

| Method | Path | Description |
|---|---|---|
| `POST` | `/documents/upload` | Multipart upload (PDF, DOCX, TXT, MD); indexed in the background |
| `GET` | `/documents` | The user's documents with status and chunk count |
| `GET` | `/documents/search?q=` | Hybrid search over the user's documents (debugging) |
| `GET` | `/documents/{id}` | Document metadata |
| `POST` | `/documents/{id}/reindex` | Re-chunk and re-embed |
| `DELETE` | `/documents/{id}` | Delete the document and its chunks |

## MCP: `/mcp`

| Method | Path | Description |
|---|---|---|
| `GET` | `/mcp/servers` | Connected servers and their status |
| `GET` | `/mcp/servers/{id}` | One server with its tools |
| `GET` | `/mcp/tools` | All discovered tools with schema, permission and risk |
| `GET` | `/mcp/tools/{id}` | One tool |
| `POST` | `/mcp/refresh` | Re-discover tools (admin only) |

## Executions: `/executions`

| Method | Path | Description |
|---|---|---|
| `GET` | `/executions` | Recent runs (users see their own) |
| `GET` | `/executions/{id}` | One run with its node events |
| `GET` | `/executions/{id}/events` | Per-node events with latency |

## Health (no prefix)

`GET /health` and `GET /health/db`.
