"""RBAC matrix (docs/04 §2) and API-key scopes."""

from __future__ import annotations

from enum import Enum


class Perm(str, Enum):
    BILLING = "org:billing"            # manage billing, delete org
    MANAGE = "org:manage"              # members, API keys, org settings
    WRITE = "content:write"            # projects, datasets, models, policies, runs, notices
    REVIEW = "runs:review"             # approve/reject runs, sign off packs
    READ = "org:read"                  # read everything in the org


ROLES = ("owner", "admin", "builder", "reviewer", "viewer")
ROLE_RANK = {r: i for i, r in enumerate(reversed(ROLES))}   # viewer=0 … owner=4

MATRIX: dict[Perm, frozenset[str]] = {
    Perm.BILLING: frozenset({"owner"}),
    Perm.MANAGE: frozenset({"owner", "admin"}),
    Perm.WRITE: frozenset({"owner", "admin", "builder"}),
    Perm.REVIEW: frozenset({"owner", "admin", "reviewer"}),
    Perm.READ: frozenset(ROLES),
}

SCOPES = frozenset({
    "projects:read", "projects:write", "datasets:write", "models:write", "runs:write",
    "runs:read", "notices:write", "ledger:read", "packs:write",
})

# What each scope needs from the creating user's role: a key never exceeds it.
SCOPE_PERM: dict[str, Perm] = {
    "projects:read": Perm.READ, "runs:read": Perm.READ, "ledger:read": Perm.READ,
    "projects:write": Perm.WRITE, "datasets:write": Perm.WRITE, "models:write": Perm.WRITE,
    "runs:write": Perm.WRITE, "notices:write": Perm.WRITE, "packs:write": Perm.WRITE,
}


def role_allows(role: str, perm: Perm) -> bool:
    return role in MATRIX[perm]
