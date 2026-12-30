# Agent Nexus Database Schema

Agent Nexus leverages PostgreSQL with the `pgvector` extension. All models use UUID primary keys and UTC timestamps.

---

## 1. Entity-Relationship Overview

```mermaid
erDiagram
    users ||--o{ conversations : owns
    users ||--o{ documents : uploads
    users ||--o{ approval_requests : resolves

    conversations ||--o{ messages : contains
    conversations ||--o{ executions : triggers

    documents ||--o{ document_chunks : splits_into
    documents ||--o{ document_access : shared_with

    executions ||--o{ execution_events : logs
    executions ||--o{ approval_requests : halts_for

    mcp_servers ||--o{ mcp_tools : hosts
```

---

## 2. Table Specifications

### `users`
- `id`: UUID (PK)
- `username`: VARCHAR(50) (Unique, Indexed)
- `email`: VARCHAR(255) (Unique, Indexed)
- `hashed_password`: VARCHAR(255)
- `role`: VARCHAR(20) (`admin`, `operator`, `user`, `viewer`)
- `is_active`: BOOLEAN
- `created_at`: TIMESTAMPTZ

### `conversations`
- `id`: UUID (PK)
- `user_id`: UUID (FK -> users.id)
- `title`: VARCHAR(255)
- `created_at`: TIMESTAMPTZ
- `updated_at`: TIMESTAMPTZ

### `messages`
- `id`: UUID (PK)
- `conversation_id`: UUID (FK -> conversations.id)
- `role`: VARCHAR(20) (`user`, `assistant`, `system`, `tool`)
- `content`: TEXT
- `citations`: JSONB (nullable)
- `tool_calls`: JSONB (nullable)
- `created_at`: TIMESTAMPTZ

### `documents`
- `id`: UUID (PK)
- `user_id`: UUID (FK -> users.id)
- `filename`: VARCHAR(255)
- `content_type`: VARCHAR(100)
- `size_bytes`: INTEGER
- `chunk_count`: INTEGER
- `status`: VARCHAR(50) (`processing`, `ready`, `error`)
- `doc_metadata`: JSONB
- `created_at`: TIMESTAMPTZ

### `document_access`
- `document_id`: UUID (PK, FK -> documents.id)
- `role`: VARCHAR(50) (PK): a role that may read this shared document

A document with no rows here is private to its uploader.

### `document_chunks`
- `id`: UUID (PK)
- `document_id`: UUID (FK -> documents.id)
- `chunk_index`: INTEGER
- `content`: TEXT
- `embedding`: vector(384) (Index: HNSW cosine distance)
- `chunk_metadata`: JSONB
- `created_at`: TIMESTAMPTZ

### `executions`
- `id`: UUID (PK)
- `conversation_id`: UUID (FK -> conversations.id)
- `status`: VARCHAR(50) (`running`, `completed`, `failed`, `paused`)
- `started_at`: TIMESTAMPTZ
- `completed_at`: TIMESTAMPTZ
- `duration_ms`: INTEGER
- `node_count`: INTEGER
- `error`: TEXT

### `execution_events`
- `id`: UUID (PK)
- `execution_id`: UUID (FK -> executions.id)
- `node_name`: VARCHAR(100)
- `status`: VARCHAR(50)
- `started_at`: TIMESTAMPTZ
- `completed_at`: TIMESTAMPTZ
- `duration_ms`: INTEGER
- `input_data`: JSONB
- `output_data`: JSONB
- `error`: TEXT

### `approval_requests`
- `id`: UUID (PK)
- `execution_id`: UUID (FK -> executions.id)
- `tool_name`: VARCHAR(100)
- `tool_args`: JSONB
- `action_hash`: VARCHAR(64) (SHA-256 parameter signature)
- `risk_level`: VARCHAR(20) (`low`, `medium`, `high`, `critical`)
- `status`: VARCHAR(20) (`pending`, `approved`, `rejected`)
- `resolved_by`: UUID (FK -> users.id)
- `rejection_reason`: TEXT
- `created_at`: TIMESTAMPTZ
- `resolved_at`: TIMESTAMPTZ
