"""Demo accounts: one per role, so visitors can explore without signing up.

The seed script creates them; with ``DEMO_MODE=true`` the API lets anyone sign in as
one of them with a single click (and nothing else: other accounts still need a password).
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class DemoAccount:
    username: str
    email: str
    full_name: str
    role: str
    title: str
    blurb: str


DEMO_ACCOUNTS: tuple[DemoAccount, ...] = (
    DemoAccount("alice", "alice@nexora.example", "Alice User", "user", "Employee",
                "Ask about policies, headcount and leave. "
                "Company finance and the board report are off-limits."),
    DemoAccount("olivia", "olivia@nexora.example", "Olivia Operator", "operator", "Operator",
                "Everything an employee can do, plus company finance data "
                "and approving others' requests."),
    DemoAccount("victor", "victor@nexora.example", "Victor Viewer", "viewer", "Viewer",
                "Read-only, no finance: the agent is never offered tools that write anything."),
    DemoAccount("admin", "admin@nexora.example", "Nexus Admin", "admin", "Admin",
                "Full access, including re-discovering MCP tools."),
)

DEMO_BY_USERNAME = {a.username: a for a in DEMO_ACCOUNTS}
DEFAULT_DEMO_USERNAME = "alice"
