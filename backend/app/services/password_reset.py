"""Forgotten passwords: the reset link and the email that carries it."""

from html import escape

from app.core.config import Settings
from app.core.security import create_password_reset_token
from app.integrations.mail import OutgoingMail
from app.models.accounts import User

RESET_PAGE = "/reset-password"


def reset_link(settings: Settings, user: User) -> str:
    token = create_password_reset_token(
        user.id, user.hashed_password, settings.secret_key, settings.password_reset_minutes
    )
    # After the "#": browsers never send that part to a server, so it stays out of access logs.
    return f"{settings.frontend_url.rstrip('/')}{RESET_PAGE}#token={token}"


def reset_mail(settings: Settings, user: User) -> OutgoingMail:
    """No name in the text: anyone can register a name, and this goes to an unverified address."""
    link = reset_link(settings, user)
    product = settings.mail_from_name
    intro = f"Someone asked to reset the password of your {product} account."
    validity = (
        f"The link works once and expires in {settings.password_reset_minutes} minutes. "
        "A new password signs you out on all devices."
    )
    ignore = "If this was not you, ignore this email. Your password stays the same."
    return OutgoingMail(
        to=user.email,
        subject=f"Reset your {product} password",
        text=f"{intro}\n\nChoose a new password:\n{link}\n\n{validity}\n\n{ignore}\n",
        html=(
            '<div style="font-family:Arial,sans-serif;font-size:15px;color:#1f2937;'
            'max-width:520px">'
            f"<p>{escape(intro)}</p>"
            f'<p><a href="{escape(link)}" style="display:inline-block;padding:10px 18px;'
            'border-radius:8px;background:#3b4fd8;color:#ffffff;text-decoration:none">'
            "Choose a new password</a></p>"
            f"<p>{escape(validity)}</p>"
            f"<p>{escape(ignore)}</p>"
            "</div>"
        ),
    )
