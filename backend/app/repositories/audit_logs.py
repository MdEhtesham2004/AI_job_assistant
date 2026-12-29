import uuid
from datetime import datetime

from sqlalchemy import func, select

from app.models.system import AuditLog
from app.repositories.base import BaseRepository


class AuditLogRepository(BaseRepository[AuditLog]):
    """Append-only: no update/delete helpers are used for audit logs."""

    model = AuditLog

    async def count_since(self, user_id: uuid.UUID, action: str, since: datetime) -> int:
        query = (
            select(func.count())
            .select_from(AuditLog)
            .where(
                AuditLog.user_id == user_id,
                AuditLog.action == action,
                AuditLog.created_at >= since,
            )
        )
        return await self.session.scalar(query) or 0
