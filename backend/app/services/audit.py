from sqlalchemy.orm import Session

from app.models import AuditLog


def log_action(
    db: Session,
    action: str,
    resource_type: str,
    resource_id: str | None,
    organization_id: int | None = None,
    user_id: int | None = None,
    request_id: str | None = None,
    details: dict[str, object] | None = None,
) -> None:
    db.add(
        AuditLog(
            organization_id=organization_id,
            user_id=user_id,
            action=action,
            resource_type=resource_type,
            resource_id=resource_id,
            request_id=request_id,
            details_json=details or {},
        )
    )
