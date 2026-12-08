"""Tool policy engine: who may run which tool, and what needs human approval.

Roles (highest first): admin > operator > user > viewer.
Each tool has a required permission (read / write / admin) and a risk tier.
Tools at MEDIUM risk or above pause the workflow for human approval.
Unknown tools are denied by default.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class Risk(StrEnum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


ROLE_PERMISSIONS: dict[str, set[str]] = {
    "admin": {"read", "write", "admin"},
    "operator": {"read", "write"},
    "user": {"read", "write"},
    "viewer": {"read"},
}
ROLES = tuple(ROLE_PERMISSIONS)


@dataclass(frozen=True)
class ToolPolicy:
    permission: str
    risk: Risk

    @property
    def approval_required(self) -> bool:
        return self.risk is not Risk.LOW


TOOL_POLICIES: dict[str, ToolPolicy] = {
    # Knowledge
    "search_knowledge": ToolPolicy("read", Risk.LOW),
    "list_documents": ToolPolicy("read", Risk.LOW),
    # Utility
    "calculate": ToolPolicy("read", Risk.LOW),
    "convert_units": ToolPolicy("read", Risk.LOW),
    "calculate_statistics": ToolPolicy("read", Risk.LOW),
    # Data (read-only, predefined queries)
    "list_queries": ToolPolicy("read", Risk.LOW),
    "query_database": ToolPolicy("read", Risk.LOW),
    "get_analytics": ToolPolicy("read", Risk.LOW),
    # Documents (writes files → human approval)
    "list_generated_files": ToolPolicy("read", Risk.LOW),
    "get_generated_file": ToolPolicy("read", Risk.LOW),
    "create_report": ToolPolicy("write", Risk.MEDIUM),
    "export_markdown": ToolPolicy("write", Risk.MEDIUM),
}


@dataclass(frozen=True)
class PolicyDecision:
    tool_name: str
    allowed: bool
    approval_required: bool
    risk: Risk
    reason: str | None = None


class PolicyEngine:
    """Evaluate a tool call against the caller's role."""

    def __init__(self, policies: dict[str, ToolPolicy] | None = None) -> None:
        self._policies = policies if policies is not None else TOOL_POLICIES

    def get_policy(self, tool_name: str) -> ToolPolicy | None:
        return self._policies.get(tool_name)

    def evaluate(self, role: str, tool_name: str) -> PolicyDecision:
        policy = self.get_policy(tool_name)
        if policy is None:
            return PolicyDecision(tool_name, False, False, Risk.CRITICAL,
                                  f"Tool '{tool_name}' has no policy and is denied by default")
        if policy.permission not in ROLE_PERMISSIONS.get(role, set()):
            return PolicyDecision(
                tool_name, False, False, policy.risk,
                f"Role '{role}' lacks '{policy.permission}' permission for '{tool_name}'",
            )
        return PolicyDecision(tool_name, True, policy.approval_required, policy.risk)

    def allowed_tools(self, role: str) -> set[str]:
        return {name for name in self._policies if self.evaluate(role, name).allowed}
