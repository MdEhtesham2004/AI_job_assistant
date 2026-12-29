"""Forgotten passwords, end to end: request → worker → email → new password."""

import asyncio
import re
import smtplib
import uuid
from collections.abc import Callable
from email.message import EmailMessage
from pathlib import Path
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.core.errors import ExternalServiceError
from app.core.security import create_password_reset_token
from app.integrations.mail import (
    LogMailer,
    MailNotConfiguredError,
    MailRejectedError,
    OutgoingMail,
    SmtpMailer,
    create_mailer,
)
from app.workers.runner import Outcome, run_task
from tests.fakes import FakeMailer, fake_services
from tests.helpers import PASSWORD, bearer, db, login, register, set_status

NEW_PASSWORD = "another-strong-passphrase"
EMAIL = "new@example.com"
RunMail = Callable[..., list[OutgoingMail]]


@pytest.fixture
def run_mail(app: FastAPI, settings: Settings, tmp_path: Path) -> RunMail:
    """Run the queued reset emails like the worker does; returns what was sent."""

    def run(mailer: FakeMailer | None = None, expect: Outcome = Outcome.SUCCEEDED):  # type: ignore[no-untyped-def]
        mailer = mailer or FakeMailer()
        services = fake_services(settings, tmp_path, mailer=mailer)
        queued = [id_ for id_, kind in app.state.dispatcher.sent if kind == "password_reset_email"]
        app.state.dispatcher.sent.clear()
        for task_id in queued:
            result = asyncio.run(run_task(task_id, settings, services=services))
            assert result.outcome is expect
        return mailer.sent

    return run


def forgot(client: TestClient, email: str = EMAIL):  # type: ignore[no-untyped-def]
    return client.post("/api/v1/auth/forgot-password", json={"email": email})


def reset(client: TestClient, token: str, password: str = NEW_PASSWORD):  # type: ignore[no-untyped-def]
    return client.post(
        "/api/v1/auth/reset-password", json={"token": token, "new_password": password}
    )


def token_in(mail: OutgoingMail) -> str:
    match = re.search(r"^http://localhost:5173/reset-password#token=(\S+)$", mail.text, re.M)
    assert match, mail.text
    return match.group(1)


def assert_invalid(response) -> None:  # type: ignore[no-untyped-def]
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "INVALID_RESET_TOKEN"


# ---------- asking for a link ----------


def test_the_emailed_link_sets_a_new_password(client: TestClient, run_mail: RunMail) -> None:
    register(client)

    assert forgot(client, "NEW@example.com").status_code == 202
    (mail,) = run_mail()

    assert mail.to == EMAIL
    assert token_in(mail) in mail.html
    assert reset(client, token_in(mail)).status_code == 200
    assert login(client, password=PASSWORD).status_code == 401
    assert login(client, password=NEW_PASSWORD).status_code == 200


def test_the_answer_does_not_reveal_whether_an_account_exists(
    client: TestClient, migrated_database: str, run_mail: RunMail
) -> None:
    register(client)
    register(client, "gone@example.com")
    set_status(migrated_database, "gone@example.com", active=False)

    known, unknown, gone = (
        forgot(client, address) for address in (EMAIL, "nobody@example.com", "gone@example.com")
    )

    assert known.status_code == unknown.status_code == gone.status_code == 202
    assert known.json() == unknown.json() == gone.json()
    assert [mail.to for mail in run_mail()] == [EMAIL]


def test_a_failure_behind_the_scenes_does_not_change_the_answer(
    app: FastAPI, client: TestClient
) -> None:
    class BrokenDispatcher:
        def send(self, task_id: uuid.UUID, task_type: str) -> None:
            raise ConnectionError("queue down")

    register(client)
    app.state.dispatcher = BrokenDispatcher()

    assert forgot(client).status_code == 202


def test_one_account_gets_at_most_three_emails_per_hour(
    app: FastAPI, client: TestClient, migrated_database: str, run_mail: RunMail
) -> None:
    """Counted per account in the database: changing the IP address does not help."""
    register(client)
    answers = []
    for _ in range(5):
        app.state.rate_limiter.reset()  # a new address every time
        answers.append(forgot(client))

    assert {a.status_code for a in answers} == {202}
    assert len(run_mail()) == 3

    db(migrated_database, "UPDATE audit_logs SET created_at = now() - interval '61 minutes'")
    forgot(client)
    assert len(run_mail()) == 1


def test_requests_are_limited_per_address(client: TestClient) -> None:
    for _ in range(5):
        forgot(client, "nobody@example.com")

    assert forgot(client, "nobody@example.com").status_code == 429


def test_without_mail_the_server_says_so_to_everybody(
    app: FastAPI, client: TestClient, settings: Settings
) -> None:
    app.state.settings = settings.model_copy(update={"smtp_host": ""})
    register(client)

    for address in (EMAIL, "nobody@example.com"):
        response = forgot(client, address)
        assert response.status_code == 503
        assert response.json()["error"]["code"] == "MAIL_NOT_CONFIGURED"
    assert app.state.dispatcher.sent == []


def test_the_link_is_never_stored(
    client: TestClient, migrated_database: str, run_mail: RunMail
) -> None:
    register(client)
    forgot(client)
    token = token_in(run_mail()[0])

    stored = db(
        migrated_database,
        "SELECT payload::text || coalesce(result::text, '') || coalesce(error, '') FROM tasks "
        "UNION ALL SELECT coalesce(data::text, '') FROM audit_logs",
    )
    assert stored and all(token not in row[0] for row in stored)


def test_a_mail_outage_is_retried_and_a_refusal_is_not(
    client: TestClient, migrated_database: str, run_mail: RunMail
) -> None:
    register(client)
    forgot(client)
    run_mail(
        FakeMailer(error=ExternalServiceError("The mail server is unavailable.")), Outcome.RETRY
    )
    assert db(migrated_database, "SELECT status FROM tasks") == [("queued",)]

    forgot(client)
    run_mail(FakeMailer(error=MailRejectedError("Refused.")), Outcome.FAILED)
    assert ("failed",) in db(migrated_database, "SELECT status FROM tasks")


# ---------- using the link ----------


def test_a_link_works_only_once(client: TestClient, run_mail: RunMail) -> None:
    register(client)
    forgot(client)
    token = token_in(run_mail()[0])

    assert reset(client, token).status_code == 200
    assert_invalid(reset(client, token, "third-password-xyz"))
    assert login(client, password=NEW_PASSWORD).status_code == 200


def test_using_one_link_ends_the_other_links(client: TestClient, run_mail: RunMail) -> None:
    register(client)
    forgot(client)
    forgot(client)
    first, second = (token_in(mail) for mail in run_mail())

    assert reset(client, second).status_code == 200
    assert_invalid(reset(client, first, "third-password-xyz"))


def test_a_link_ends_when_the_password_is_changed_another_way(
    client: TestClient, run_mail: RunMail
) -> None:
    access = register(client).json()["access_token"]
    forgot(client)
    token = token_in(run_mail()[0])
    client.post(
        "/api/v1/auth/change-password",
        json={"current_password": PASSWORD, "new_password": NEW_PASSWORD},
        headers=bearer(access),
    )

    assert_invalid(reset(client, token, "third-password-xyz"))


def _user(url: str) -> tuple[uuid.UUID, str]:
    return db(url, "SELECT id, hashed_password FROM users WHERE email = :e", e=EMAIL)[0]  # type: ignore[return-value]


def test_expired_and_wrong_links_are_rejected(
    client: TestClient, settings: Settings, migrated_database: str
) -> None:
    access = register(client).json()["access_token"]
    user_id, hashed = _user(migrated_database)
    make: Any = create_password_reset_token
    good = make(user_id, hashed, settings.secret_key, 30)
    head, body, signature = good.split(".")

    bad = {
        "expired": make(user_id, hashed, settings.secret_key, -1),
        "another key": make(user_id, hashed, "x" * 40, 30),
        "another user": make(uuid.uuid4(), hashed, settings.secret_key, 30),
        "another password": make(user_id, "other-hash", settings.secret_key, 30),
        "tampered": f"{head}.{body}.{signature[::-1]}",
        "an access token": access,
        "garbage": "garbage-token-value",
    }
    for token in bad.values():
        assert_invalid(reset(client, token))
    assert login(client).status_code == 200  # the password is untouched


def test_a_weak_password_does_not_use_up_the_link(client: TestClient, run_mail: RunMail) -> None:
    register(client)
    forgot(client)
    token = token_in(run_mail()[0])

    weak = reset(client, token, "aaaaaaaaaaaa")

    assert weak.status_code == 422
    assert weak.json()["error"]["code"] == "WEAK_PASSWORD"
    assert reset(client, token).status_code == 200


def test_a_deactivated_account_cannot_use_its_link(
    client: TestClient, migrated_database: str, run_mail: RunMail
) -> None:
    register(client)
    forgot(client)
    token = token_in(run_mail()[0])
    set_status(migrated_database, EMAIL, active=False)

    assert_invalid(reset(client, token))


def test_a_reset_signs_out_every_device_at_once(app: FastAPI, run_mail: RunMail) -> None:
    with TestClient(app) as laptop, TestClient(app) as phone:
        laptop_token = register(laptop).json()["access_token"]
        phone_token = login(phone).json()["access_token"]
        forgot(phone)

        assert reset(phone, token_in(run_mail()[0])).status_code == 200

        for device, token in ((laptop, laptop_token), (phone, phone_token)):
            assert device.post("/api/v1/auth/refresh").status_code == 401
            assert device.get("/api/v1/users/me", headers=bearer(token)).status_code == 401


# ---------- the SMTP client ----------


class FakeSmtp:
    """Stands in for smtplib.SMTP / SMTP_SSL and records the conversation."""

    error: Exception | None = None
    log: list[Any] = []

    def __init__(self, host: str, port: int, **_: Any) -> None:
        self.log.append(("connect", host, port))

    def __enter__(self) -> "FakeSmtp":
        return self

    def __exit__(self, *_: object) -> None: ...

    def close(self) -> None:
        self.log.append("close")

    def starttls(self, *, context: Any) -> None:
        assert context.check_hostname
        self.log.append("starttls")

    def login(self, user: str, password: str) -> None:
        self.log.append(("login", user, password))

    def send_message(self, message: EmailMessage) -> None:
        if self.error:
            raise self.error
        self.log.append(message)


MAIL = OutgoingMail(to="you@example.com", subject="Hello", text="Plain", html="<p>Rich</p>")


@pytest.fixture
def smtp(monkeypatch: pytest.MonkeyPatch) -> type[FakeSmtp]:
    class Smtp(FakeSmtp):
        log: list[Any] = []

    monkeypatch.setattr(smtplib, "SMTP", Smtp)
    monkeypatch.setattr(smtplib, "SMTP_SSL", Smtp)
    return Smtp


async def test_smtp_encrypts_before_signing_in(settings: Settings, smtp: type[FakeSmtp]) -> None:
    mailer = SmtpMailer(
        settings.model_copy(update={"smtp_username": "app", "smtp_password": "secret"})
    )

    await mailer.send(MAIL)

    *conversation, message = smtp.log
    assert conversation == [("connect", "smtp.test", 587), "starttls", ("login", "app", "secret")]
    assert message["From"] == "FindMyJobs <no-reply@example.com>"
    assert message["To"] == "you@example.com"
    assert message.get_body(("plain",)).get_content().strip() == "Plain"
    assert message.get_body(("html",)).get_content().strip() == "<p>Rich</p>"


async def test_smtp_over_ssl(settings: Settings, smtp: type[FakeSmtp]) -> None:
    update = {"smtp_security": "ssl", "smtp_port": 465}

    await SmtpMailer(settings.model_copy(update=update)).send(MAIL)

    assert smtp.log[0] == ("connect", "smtp.test", 465)
    assert "starttls" not in smtp.log


@pytest.mark.parametrize(
    ("error", "expected"),
    [
        (smtplib.SMTPAuthenticationError(535, b"bad"), MailRejectedError),
        (smtplib.SMTPRecipientsRefused({"you@example.com": (550, b"no")}), MailRejectedError),
        (smtplib.SMTPRecipientsRefused({"you@example.com": (450, b"later")}), ExternalServiceError),
        (smtplib.SMTPServerDisconnected("gone"), ExternalServiceError),
        (TimeoutError(), ExternalServiceError),
    ],
)
async def test_smtp_errors(
    settings: Settings, smtp: type[FakeSmtp], error: Exception, expected: type[Exception]
) -> None:
    smtp.error = error

    with pytest.raises(expected) as caught:
        await SmtpMailer(settings).send(MAIL)
    assert "you@example.com" not in str(caught.value)


def test_mailer_choice(settings: Settings) -> None:
    off = {"smtp_host": ""}

    assert isinstance(create_mailer(settings), SmtpMailer)
    dev = settings.model_copy(update={**off, "app_env": "development"})
    assert isinstance(create_mailer(dev), LogMailer)
    with pytest.raises(MailNotConfiguredError):
        create_mailer(settings.model_copy(update={**off, "app_env": "production"}))
