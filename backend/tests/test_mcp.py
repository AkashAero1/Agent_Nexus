"""MCP discovery and invocation over the real protocol (in-memory transport)."""

from __future__ import annotations

from backend.app.mcp.client_manager import model_facing_schema
from backend.app.security.policies import TOOL_POLICIES


async def test_discovers_all_four_servers(platform):
    servers = platform.servers.values()
    assert all(s.connected for s in servers), [s.error for s in servers]
    names = {t.name for t in platform.tools}
    assert {"search_knowledge", "calculate", "create_report", "query_database"} <= names


async def test_every_discovered_tool_has_a_policy(platform):
    missing = {t.name for t in platform.tools} - set(TOOL_POLICIES)
    assert not missing, f"tools without a policy would be denied: {missing}"


async def test_user_id_is_hidden_from_the_model(platform):
    schema = model_facing_schema(platform.get_tool("search_knowledge"))
    assert "user_id" not in schema["properties"]
    assert "user_id" not in schema.get("required", [])
    assert "query" in schema["properties"]


async def test_calculate(platform):
    result = await platform.call_tool("calculate", {"expression": "sqrt(144) + 2 * 3"})
    assert result.success
    assert result.result["result"] == 18


async def test_calculator_refuses_code(platform):
    result = await platform.call_tool("calculate", {"expression": "__import__('os')"})
    assert not result.success


async def test_query_database_returns_real_rows(platform):
    result = await platform.call_tool("query_database",
                                      {"query_id": "department_headcount", "role": "user"})
    assert result.success
    rows = result.result["rows"]
    assert sum(r["headcount"] for r in rows) == 45
    assert rows[0]["department"] == "Engineering"


async def test_query_database_rejects_unknown_query(platform):
    result = await platform.call_tool("query_database", {"query_id": "DROP TABLE employees",
                                                         "role": "admin"})
    assert not result.success
    assert "Unknown query_id" in result.error


async def test_analytics_growth(platform):
    result = await platform.call_tool("get_analytics", {"year": 2025, "role": "admin"})
    assert result.success
    assert result.result["revenue_growth_pct"] > 0
    assert result.result["employee_count"] == 45


async def test_unknown_tool(platform):
    result = await platform.call_tool("format_hard_drive", {})
    assert not result.success


def test_simplified_schemas_keep_properties_named_like_keywords():
    """A parameter called "title" must survive; every required name must be defined."""
    from backend.app.agents.nodes.agent import _simplify_schema

    schema = {
        "type": "object",
        "title": "create_reportArguments",
        "properties": {
            "title": {"type": "string", "title": "Title"},
            "year": {"anyOf": [{"type": "integer"}, {"type": "null"}], "default": None},
        },
        "required": ["title"],
    }
    out = _simplify_schema(schema)
    assert "title" not in {k for k in out if k != "properties"}
    assert out["properties"]["title"] == {"type": "string"}
    assert out["properties"]["year"] == {"type": "integer"}
    assert set(out["required"]) <= set(out["properties"])


def test_create_report_does_not_repeat_the_title(tmp_path, monkeypatch):
    from pathlib import Path

    from backend.app.mcp.servers import document_server

    monkeypatch.setattr(document_server, "_output_dir", lambda: tmp_path)
    tool = getattr(document_server.create_report, "fn", document_server.create_report)
    result = tool(title="Headcount", content="# Headcount\n\nBody text")
    text = next(Path(tmp_path).glob("*.md")).read_text(encoding="utf-8")
    assert text.count("# Headcount") == 1 and "Body text" in text
    assert result["status"] == "created"
