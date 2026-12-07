"""Dashboard RBAC (people who log into the console). Separate from app/rbac.py, which limits the MODEL's MCP tools.

Two roles. admin = everything. user = deliberately minimal for now; widen it HERE only.
Every /api route declares the one permission it needs (users.require); the UI hides links using the same list from /api/me.

People management (add/edit people, assign roles, set passwords) is NOT a permission here on purpose: it's gated
by `is_super` directly (app/users.py `require_super`), so even an `admin` user can't grant themselves or anyone
else more access. Only the one super admin (SUPERADMIN_* env, app/users.py `ensure_superadmin`) can.
"""
PERMS = {
    "home.view", "agents.view", "agents.manage", "inbox.view", "results.view",
    "knowledge.view", "activity.view", "campaigns.view", "templates.view", "settings.view", "offers.view", "offers.manage", "feedback.view", "feedback.manage", "agents.test",
    "tests.view", "tests.manage",
}
ROLE_PERMS: dict[str, frozenset] = {
    "admin": frozenset(PERMS),
    "user": frozenset({"home.view", "agents.view", "inbox.view", "results.view", "tests.view"}),
}
assert all(p <= PERMS for p in ROLE_PERMS.values())


def perms_for(role: str) -> list[str]:
    return sorted(ROLE_PERMS.get(role, ()))  # unknown role -> nothing (deny by default)
