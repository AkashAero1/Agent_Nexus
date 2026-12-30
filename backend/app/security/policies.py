"""Tool policy engine: who may run which tool, and what needs human approval.

Roles (highest first): admin > operator > user > viewer.
Each tool has a required permission (read / write / finance / admin) and a risk tier.
Tools at MEDIUM risk or above pause the workflow for human approval.
Unknown tools are denied by default.

Access is checked at two levels:
- tool level: may this role use this tool at all?
- data level: for tools that serve several kinds of data (``query_database``), may
  this role see the data this particular call asks for? Company finance (sales,
  revenue, expenses, profit) needs the ``finance`` permission.
The data server checks the same rules again, so a bug in one place does not leak data.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import Any


class Risk(StrEnum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


ROLE_PERMISSIONS: dict[str, set[str]] = {
    "admin": {"read", "write", "finance", "admin"},
    "operator": {"read", "write", "finance"},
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
    "query_database": ToolPolicy("read", Risk.LOW),  # plus a per-query check below
    "get_analytics": ToolPolicy("finance", Risk.LOW),  # revenue, expenses, profit
    # Documents (writes files → human approval)
    "list_generated_files": ToolPolicy("read", Risk.LOW),
    "get_generated_file": ToolPolicy("read", Risk.LOW),
    "create_report": ToolPolicy("write", Risk.MEDIUM),
    "export_markdown": ToolPolicy("write", Risk.MEDIUM),
}


# Data-level sensitivity: the permission each predefined query needs.
# Any query that reveals sales, revenue, expenses or profit is company finance.
QUERY_PERMISSIONS: dict[str, str] = {
    "monthly_sales": "finance",
    "sales_by_region": "finance",
    "top_products": "finance",
    "quarterly_performance": "finance",
    "department_headcount": "read",
    "leave_balances": "read",
}

# Tools whose required permission depends on an argument: tool -> (argument, rules).
ARGUMENT_PERMISSIONS: dict[str, tuple[str, dict[str, str]]] = {
    "query_database": ("query_id", QUERY_PERMISSIONS),
}


def role_can(role: str, permission: str) -> bool:
    return permission in ROLE_PERMISSIONS.get(role, set())


def queries_for(role: str) -> list[str]:
    """The predefined queries this role may run."""
    return [qid for qid, perm in QUERY_PERMISSIONS.items() if role_can(role, perm)]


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

    def evaluate_call(self, role: str, tool_name: str,
                      arguments: dict[str, Any] | None) -> PolicyDecision:
        """Tool-level check, then the data-level check for this call's arguments."""
        decision = self.evaluate(role, tool_name)
        if not decision.allowed or tool_name not in ARGUMENT_PERMISSIONS:
            return decision
        arg_name, rules = ARGUMENT_PERMISSIONS[tool_name]
        value = (arguments or {}).get(arg_name)
        needed = rules.get(value) if isinstance(value, str) else None
        if needed is None:  # unknown value: deny by default
            allowed = sorted(v for v, p in rules.items() if role_can(role, p))
            return PolicyDecision(tool_name, False, False, decision.risk,
                                  f"Unknown {arg_name} '{value}'. Allowed for role '{role}': "
                                  f"{', '.join(allowed)}")
        if not role_can(role, needed):
            return PolicyDecision(tool_name, False, False, decision.risk,
                                  f"Access denied: role '{role}' lacks '{needed}' permission "
                                  f"for {arg_name} '{value}'")
        return decision

    def allowed_tools(self, role: str) -> set[str]:
        return {name for name in self._policies if self.evaluate(role, name).allowed}
