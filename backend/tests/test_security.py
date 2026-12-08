"""Policy engine, argument validation, approval binding and tokens."""

from __future__ import annotations

import uuid

from backend.app.security.approval_service import ApprovalService
from backend.app.security.auth import (
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    verify_password,
)
from backend.app.security.policies import PolicyEngine, Risk
from backend.app.security.validation import validate_arguments

engine = PolicyEngine()


def test_read_tools_allowed_for_every_role():
    for role in ("admin", "operator", "user", "viewer"):
        decision = engine.evaluate(role, "query_database")
        assert decision.allowed and not decision.approval_required


def test_write_tools_need_approval():
    decision = engine.evaluate("user", "create_report")
    assert decision.allowed
    assert decision.approval_required
    assert decision.risk is Risk.MEDIUM


def test_viewer_cannot_write():
    decision = engine.evaluate("viewer", "create_report")
    assert not decision.allowed
    assert "lacks 'write'" in decision.reason


def test_unknown_tool_denied_by_default():
    decision = engine.evaluate("admin", "drop_all_tables")
    assert not decision.allowed
    assert decision.risk is Risk.CRITICAL


def test_unknown_role_gets_nothing():
    assert engine.allowed_tools("hacker") == set()


def test_validation_coerces_llm_numbers():
    schema = {"properties": {"year": {"anyOf": [{"type": "integer"}, {"type": "null"}]},
                             "query_id": {"type": "string"}},
              "required": ["query_id"]}
    result = validate_arguments({"query_id": "monthly_sales", "year": 2025.0}, schema)
    assert result.valid
    assert result.arguments["year"] == 2025 and isinstance(result.arguments["year"], int)


def test_validation_rejects_missing_unknown_and_wrong_types():
    schema = {"properties": {"expression": {"type": "string"}}, "required": ["expression"]}
    assert not validate_arguments({}, schema).valid
    assert not validate_arguments({"expression": "1+1", "user_id": "x"}, schema).valid
    assert not validate_arguments({"expression": ["1+1"]}, schema).valid


def test_validation_keeps_markdown_intact():
    schema = {"properties": {"content": {"type": "string"}}}
    md = "# Title\n\n-- a dash list\n## Section"
    assert validate_arguments({"content": md}, schema).arguments["content"] == md


def test_action_hash_binds_exact_arguments():
    h1 = ApprovalService.compute_action_hash("create_report", {"title": "A", "content": "x"})
    h2 = ApprovalService.compute_action_hash("create_report", {"content": "x", "title": "A"})
    h3 = ApprovalService.compute_action_hash("create_report", {"title": "B", "content": "x"})
    assert h1 == h2 != h3


def test_password_hashing():
    hashed = hash_password("correct horse battery staple")
    assert verify_password("correct horse battery staple", hashed)
    assert not verify_password("wrong", hashed)
    assert not verify_password("anything", "not-a-bcrypt-hash")


def test_tokens_are_typed():
    uid = uuid.uuid4()
    access = create_access_token(uid, "alice", "user")
    refresh = create_refresh_token(uid)
    assert decode_token(access, "access") == uid
    assert decode_token(refresh, "refresh") == uid
    assert decode_token(refresh, "access") is None  # refresh token can't be used as access
    assert decode_token(access + "tampered", "access") is None
