from __future__ import annotations

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request

from app.services.auth.provider import AuthProvider, AuthPrincipal
from app.dependencies import monitoring_service_dependency


class AuthenticationMiddleware(BaseHTTPMiddleware):
    def __init__(self, app, auth_provider: AuthProvider) -> None:
        super().__init__(app)
        self.auth_provider = auth_provider

    async def dispatch(self, request: Request, call_next):
        auth_header = request.headers.get("Authorization", "")
        token = auth_header.split(" ", 1)[1].strip() if auth_header.lower().startswith("bearer ") else None

        try:
            principal: AuthPrincipal = await self.auth_provider.verify_jwt(token)
            request.state.auth_principal = principal
            
            # If a token was provided but did not yield a valid user, record auth failure
            if token and (not principal or not principal.user_id):
                try:
                    monitoring = monitoring_service_dependency()
                    email_val = getattr(principal, "email", None) if principal else None
                    monitoring.record_auth_failure(email=email_val, reason="Invalid token claims")
                except Exception:
                    pass
        except Exception as exc:
            # Record authentication failure metric on verification errors
            try:
                monitoring = monitoring_service_dependency()
                monitoring.record_auth_failure(email=None, reason=str(exc))
            except Exception:
                pass
            raise exc

        return await call_next(request)
