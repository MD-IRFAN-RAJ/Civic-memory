from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass(frozen=True)
class AuthPrincipal:
    user_id: str | None
    email: str | None
    role: str
    is_anonymous: bool
    claims: dict


class AuthProvider(ABC):
    @abstractmethod
    async def verify_jwt(self, token: str | None) -> AuthPrincipal:
        raise NotImplementedError


class LocalAuthProvider(AuthProvider):
    async def verify_jwt(self, token: str | None) -> AuthPrincipal:
        if not token:
            return AuthPrincipal(user_id=None, email=None, role="public_user", is_anonymous=True, claims={})
            
        if token == "mock-super-token":
            return AuthPrincipal(
                user_id="mock-super-uid",
                email="super@example.com",
                role="super_admin",
                is_anonymous=False,
                claims={"role": "super_admin", "firebase": {"sign_in_provider": "password"}},
            )
            
        if token == "mock-admin-token":
            return AuthPrincipal(
                user_id="mock-admin-uid",
                email="admin@example.com",
                role="community_admin",
                is_anonymous=False,
                claims={"role": "community_admin", "firebase": {"sign_in_provider": "password"}},
            )

        if token == "mock-google-token":
            return AuthPrincipal(
                user_id="mock-google-uid",
                email="google-user@example.com",
                role="committee_member",
                is_anonymous=False,
                claims={"role": "committee_member", "firebase": {"sign_in_provider": "google.com"}},
            )

        if token == "mock-email-token":
            return AuthPrincipal(
                user_id="mock-email-uid",
                email="email-user@example.com",
                role="committee_member",
                is_anonymous=False,
                claims={"role": "committee_member", "firebase": {"sign_in_provider": "password"}},
            )

        if token == "mock-anonymous-token":
            return AuthPrincipal(
                user_id="mock-anon-uid",
                email=None,
                role="public_user",
                is_anonymous=True,
                claims={"role": "public_user", "firebase": {"sign_in_provider": "anonymous"}},
            )

        # Fallback default
        return AuthPrincipal(
            user_id="mock-user-uid",
            email="user@example.com",
            role="committee_member",
            is_anonymous=False,
            claims={"role": "committee_member", "firebase": {"sign_in_provider": "password"}},
        )
