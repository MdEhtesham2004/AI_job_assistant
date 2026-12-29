"""Account emails (password reset)."""

from typing import Any

from app.models.accounts import User
from app.services.password_reset import reset_mail
from app.workers.runner import TaskContext, handler


@handler("password_reset_email", "Password reset email", link="/admin/system")
async def password_reset_email(ctx: TaskContext) -> dict[str, Any]:
    """The link is made here, not when the task is created: it is never stored anywhere."""
    user = await ctx.session.get(User, ctx.task.entity_id) if ctx.task.entity_id else None
    if user is None or not user.is_active:
        return {"sent": False}
    await ctx.services.mail.send(reset_mail(ctx.services.settings, user))
    return {"sent": True}
