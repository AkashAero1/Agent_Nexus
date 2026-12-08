# Agent Nexus Security Model

## 1. Principle

The LLM is treated as an untrusted planner. It can only *propose* tool calls. Whether a call runs is decided by deterministic code in the `guard` node, using the authenticated user's identity from the JWT, never from anything the model wrote.

For each proposed call, the guard checks in order:

1. **Policy.** Does the user's role have the tool's permission? Unknown tools are denied.
2. **Existence.** Is the tool actually served by a connected MCP server?
3. **Validation.** Do the arguments match the tool's JSON schema? It checks required fields, rejects unknown fields, coerces types (e.g. `2025.0` → `2025`) and strips null bytes.
4. **Approval.** If the tool's risk is MEDIUM or higher, the run pauses for a human decision.

Platform-owned parameters (`user_id`) are removed from the schemas the model sees and injected server-side. A prompt-injected "search alice's documents" can't work, because the model has no way to pass a user id.

---

## 2. Roles

| Role | Permissions | Notes |
|---|---|---|
| `admin` | read, write, admin | Can refresh the MCP catalog and decide any approval |
| `operator` | read, write | Can decide any approval |
| `user` | read, write | Can decide only their own approvals |
| `viewer` | read | Write tools are not offered to the model at all |

Self-registration always creates a `user`; the role can't be chosen at sign-up. Requests without a valid access token get a 401. There is no anonymous fallback.

---

## 3. Tool risk tiers

| Tool | Permission | Risk | Approval |
|---|---|---|---|
| `search_knowledge`, `list_documents` | read | LOW | no |
| `calculate`, `convert_units`, `calculate_statistics` | read | LOW | no |
| `list_queries`, `query_database`, `get_analytics` | read | LOW | no (read-only DB, whitelisted queries) |
| `list_generated_files`, `get_generated_file` | read | LOW | no |
| `create_report`, `export_markdown` | write | MEDIUM | **yes** |

`HIGH` and `CRITICAL` tiers exist in `policies.py` for future tools. Anything at MEDIUM or above requires approval.

---

## 4. Approval binding

When the guard pauses a call it stores an `approval_requests` row with:

```
action_hash = SHA-256( canonical_json({"tool_name": name, "arguments": args}) )
```

using sorted keys and compact separators. When the run resumes, the guard:

1. re-reads the approval row from the database (the resume value alone is not trusted),
2. checks that it is `approved`, belongs to this execution, and that the hash still matches the pending call,
3. only then lets the call through.

Each approval can be decided once; a second decision returns `409 Conflict`. Creating an approval is idempotent per `(execution_id, action_hash)`, so a graph replay never creates duplicates.

---

## 5. Authentication

- Passwords are hashed with bcrypt.
- Access tokens (short-lived) and refresh tokens are signed with `JWT_SECRET` (HS256, PyJWT). Each carries a `type` claim, so a refresh token can't be used as an access token.
- The frontend refreshes once on a 401 and sends the user back to sign in only if that fails.

---

## 6. Audit trail

Every run is recorded:
- `executions`: status, timing, errors.
- `execution_events`: one row per graph node, approval request and decision, with latency.
- `tool_executions`: tool, arguments, result or error, and duration.
- `approval_requests`: who decided, when, and why.

All of it is visible in the **Execution Traces** and **Approvals** pages.
