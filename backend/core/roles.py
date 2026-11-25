"""Ruoli applicativi, mappati su gruppi Django (Discovery §5.2)."""

from __future__ import annotations

from django.contrib.auth.models import Group

SOLUTION_ARCHITECT = "solution_architect"
LEAD_SOLUTION = "lead_solution"
MONITORAGGIO = "monitoraggio"
ADMIN = "admin"

ALL_ROLES = (SOLUTION_ARCHITECT, LEAD_SOLUTION, MONITORAGGIO, ADMIN)

LABELS = {
    SOLUTION_ARCHITECT: "Solution Architect",
    LEAD_SOLUTION: "Lead Solution",
    MONITORAGGIO: "Monitoraggio",
    ADMIN: "Amministratore",
}


def ensure_groups() -> list[Group]:
    """Crea i gruppi mancanti. Idempotente, invocata da post_migrate e dal setup."""
    return [Group.objects.get_or_create(name=role)[0] for role in ALL_ROLES]


def roles_of(user) -> set[str]:
    if user is None or not user.is_authenticated:
        return set()
    roles = set(user.groups.values_list("name", flat=True)) & set(ALL_ROLES)
    if user.is_superuser:
        roles.add(ADMIN)
    return roles


def has_role(user, *roles: str) -> bool:
    return bool(roles_of(user) & set(roles))


def is_admin(user) -> bool:
    return has_role(user, ADMIN)
