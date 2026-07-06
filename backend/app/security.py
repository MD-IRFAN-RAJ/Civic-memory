from dataclasses import dataclass
from enum import Enum

from fastapi import Depends, HTTPException, Request


class Role(str, Enum):
    PUBLIC_USER = "public_user"
    MEMBER = "committee_member"
    COMMITTEE_MEMBER = "committee_member"
    COMMUNITY_ADMIN = "community_admin"
    SUPER_ADMIN = "super_admin"


@dataclass(frozen=True)
class Principal:
    user_id: str | None
    email: str | None
    role: Role
    claims: dict


_ROLE_PRIORITY = {
    Role.PUBLIC_USER: 0,
    Role.COMMITTEE_MEMBER: 1,
    Role.COMMUNITY_ADMIN: 2,
    Role.SUPER_ADMIN: 3,
}


def _normalize_role(raw_role: str | None) -> Role:
    if not raw_role:
        return Role.PUBLIC_USER

    lowered = raw_role.lower()
    legacy_map = {
        "anonymous": Role.PUBLIC_USER,
        "member": Role.COMMITTEE_MEMBER,
        "admin": Role.COMMUNITY_ADMIN,
    }
    if lowered in legacy_map:
        return legacy_map[lowered]

    return Role(lowered) if lowered in {r.value for r in Role} else Role.PUBLIC_USER


def get_current_principal(request: Request) -> Principal:
    auth_principal = getattr(request.state, "auth_principal", None)
    if auth_principal is None:
        return Principal(user_id=None, email=None, role=Role.PUBLIC_USER, claims={})

    return Principal(
        user_id=auth_principal.user_id,
        email=auth_principal.email,
        role=_normalize_role(auth_principal.role),
        claims=auth_principal.claims,
    )


def require_role(minimum_role: Role):
    def _check(principal: Principal = Depends(get_current_principal)) -> Principal:
        if _ROLE_PRIORITY[principal.role] < _ROLE_PRIORITY[minimum_role]:
            raise HTTPException(status_code=403, detail="Insufficient permissions")
        return principal

    return _check
