from __future__ import annotations

import os

import firebase_admin
from firebase_admin import auth, credentials

from app.core.settings import AppSettings
from app.services.auth.provider import AuthPrincipal, AuthProvider


class FirebaseAuthProvider(AuthProvider):
    def __init__(self, settings: AppSettings) -> None:
        self.settings = settings
        self._initialized = False
        self._initialize()

    def _initialize(self) -> None:
        if self._initialized:
            return
        if not self.settings.firebase_credentials_path or not os.path.exists(self.settings.firebase_credentials_path):
            self._initialized = True
            return

        if not firebase_admin._apps:
            cred = credentials.Certificate(self.settings.firebase_credentials_path)
            firebase_admin.initialize_app(cred, {"projectId": self.settings.firebase_project_id})
        self._initialized = True

    async def verify_jwt(self, token: str | None) -> AuthPrincipal:
        if not token:
            return AuthPrincipal(user_id=None, email=None, role="public_user", is_anonymous=True, claims={})

        if token.startswith("mock-"):
            from app.services.auth.provider import LocalAuthProvider
            return await LocalAuthProvider().verify_jwt(token)

        decoded = auth.verify_id_token(token)
        custom_claims = decoded.get("claims", {}) if isinstance(decoded.get("claims"), dict) else {}
        
        # Check sign-in provider to identify anonymous users
        sign_in_provider = decoded.get("firebase", {}).get("sign_in_provider")
        is_anonymous = bool(sign_in_provider == "anonymous")
        
        # Resolve role: Check custom claims first, then default based on sign-in type
        role = custom_claims.get("role") or decoded.get("role")
        if not role:
            role = "public_user" if is_anonymous else "committee_member"

        return AuthPrincipal(
            user_id=decoded.get("uid"),
            email=decoded.get("email"),
            role=role,
            is_anonymous=is_anonymous,
            claims=decoded,
        )
