"""Phase 13: reply tracking, bounces, confirmations, follow-ups, no-response, automation."""

import asyncio
import base64
import email
import uuid
from datetime import UTC, datetime
from email import policy
from pathlib import Path
from typing import Any

import httpx
import pytest
import respx
from fakeredis.aioredis import FakeRedis
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.core.errors import ExternalServiceError
from app.db.session import create_engine, create_session_factory
from app.domain.outreach import asks_not_to_be_contacted, is_bounce, reply_subject
from app.integrations.ai import AiClient
from app.integrations.gmail import parse_message
from app.services.automation import dispatch_automations
from app.services.replies import PollResult, ReplyTracker
from app.services.tasks import RecordingDispatcher
from app.workers.runner import Outcome
from tests.fakes import FakeJobSource, chat_response, make_job
from tests.helpers import db
from tests.test_analysis import JD, MATCH
from tests.test_jobs import _search_and_run
from tests.test_outreach import (
    AI_URL,
    API,
    EMAIL_PARAGRAPHS,
    GMAIL,
    HIRING,
    SENT_URL,
    FakePosts,
    _connect_gmail,
    _draft,
    _email_application,
    _pending_tasks,
    _post,
    _setup,
    _work,
)

MESSAGES = f"{GMAIL}/gmail/v1/users/me/messages"
THREADS = f"{GMAIL}/gmail/v1/users/me/threads"
HISTORY = f"{GMAIL}/gmail/v1/users/me/history"
RECRUITER = "priya1@acme.com"


def _b64(text: str) -> str:
    return base64.urlsafe_b64encode(text.encode()).decode().rstrip("=")


def gmail_message(
    message_id: str,
    *,
    sender: str = f"Priya Sharma <{RECRUITER}>",
    to: str = "asha@gmail.com",
    subject: str = "Re: Application",
    text: str = "Thanks!",
    thread: str = "thread-1",
    html: bool = False,
) -> dict[str, Any]:
    part = {"mimeType": "text/html" if html else "text/plain", "body": {"data": _b64(text)}}
    return {
        "id": message_id,
        "threadId": thread,
        "labelIds": ["INBOX", "UNREAD"],
        "internalDate": str(int(datetime.now(UTC).timestamp() * 1000)),
        "payload": {
            "mimeType": "multipart/alternative",
            "headers": [
                {"name": "From", "value": sender},
                {"name": "To", "value": to},
                {"name": "Subject", "value": subject},
                {"name": "Message-Id", "value": f"<{message_id}@mail.gmail.com>"},
            ],
            "parts": [part],
        },
    }


# ---------- rules ----------


def test_bounce_no_contact_and_message_parsing() -> None:
    assert is_bounce("mailer-daemon@googlemail.com", "Delivery Status Notification (Failure)")
    assert is_bounce("postmaster@acme.com", "anything")
    assert not is_bounce("priya@acme.com", "Re: Application")
    assert asks_not_to_be_contacted("Please stop emailing me.")
    assert asks_not_to_be_contacted("Do not contact me again")
    assert not asks_not_to_be_contacted("Please contact me on Monday")
    assert reply_subject("Application") == "Re: Application"
    assert reply_subject("RE: Application") == "RE: Application"
    parsed = parse_message(gmail_message("m1", text="<p>Hello <b>there</b></p><br>Bye", html=True))
    assert parsed.from_address == RECRUITER and parsed.from_name == "Priya Sharma"
    assert "Hello" in parsed.text and "<b>" not in parsed.text and "Bye" in parsed.text
    assert parsed.rfc822_message_id == "<m1@mail.gmail.com>"


# ---------- helpers ----------


def _poll(app: FastAPI, settings: Settings, user_id: str) -> PollResult:
    async def go() -> PollResult:
        engine = create_engine(settings)
        async with create_session_factory(engine)() as session:
            result = await ReplyTracker(
                session, uuid.UUID(user_id), settings, AiClient(settings, FakeRedis())
            ).poll()
        await engine.dispose()
        return result

    return asyncio.run(go())


def _sent_application(app, client, url, settings, tmp_path):  # type: ignore[no-untyped-def]
    """Gmail connected, one email application sent (Gmail ids msg-1 / thread-1)."""
    user_id, user = _setup(app, client, url, settings, tmp_path)
    _connect_gmail(client, user)
    application, contact = _email_application(app, client, url, settings, tmp_path, user, user_id)
    respx.post(AI_URL).mock(
        return_value=chat_response({"subject": "Application", "paragraphs": EMAIL_PARAGRAPHS})
    )
    draft = _draft(app, client, settings, tmp_path, user, application["id"])
    client.post(f"{API}/emails/{draft['id']}/approve", headers=user)
    respx.post(SENT_URL).mock(
        return_value=httpx.Response(200, json={"id": "msg-1", "threadId": "thread-1"})
    )
    # After sending we read the Message-ID Gmail really used.
    respx.get(f"{MESSAGES}/msg-1").mock(
        return_value=httpx.Response(
            200,
            json={
                "payload": {"headers": [{"name": "Message-Id", "value": "<real-1@mail.gmail.com>"}]}
            },
        )
    )
    assert _work(app, settings, _pending_tasks(app, "email_send")[0], tmp_path) is Outcome.SUCCEEDED
    return user_id, user, application, contact, draft


def _reply_in_thread(message: dict[str, Any]) -> None:
    """First poll (no history id yet): the tracked thread is read once."""
    respx.get(f"{THREADS}/thread-1").mock(
        return_value=httpx.Response(
            200,
            json={
                "messages": [
                    {"id": "msg-1", "threadId": "thread-1", "labelIds": ["SENT"]},
                    {"id": message["id"], "threadId": "thread-1", "labelIds": ["INBOX"]},
                ]
            },
        )
    )
    respx.get(f"{MESSAGES}/{message['id']}").mock(return_value=httpx.Response(200, json=message))


def _reading(
    category: str, confidence: float, action: str = "Reply with 2-3 time slots"
) -> httpx.Response:
    return chat_response(
        {
            "category": category,
            "confidence": confidence,
            "summary": "The recruiter asks for a call on Thursday.",
            "suggested_action": action,
        }
    )


# ---------- replies ----------


@respx.mock
def test_interview_invite_moves_the_application_and_is_shown_in_the_timeline(
    app: FastAPI,
    client: TestClient,
    migrated_database: str,
    gmail_settings: Settings,
    tmp_path: Path,
) -> None:
    user_id, user, application, _, _ = _sent_application(
        app, client, migrated_database, gmail_settings, tmp_path
    )
    _reply_in_thread(gmail_message("r-1", text="Can we schedule an interview on Thursday?"))
    respx.post(AI_URL).mock(return_value=_reading("interview_invite", 0.92))

    first = _poll(app, gmail_settings, user_id)
    respx.get(HISTORY).mock(
        return_value=httpx.Response(200, json={"historyId": "101", "history": []})
    )
    second = _poll(app, gmail_settings, user_id)

    detail = client.get(f"{API}/applications/{application['id']}", headers=user).json()
    replies = client.get(f"{API}/applications/{application['id']}/replies", headers=user).json()
    assert (first.replies, first.status_changes, second.replies) == (1, 1, 0)
    assert detail["status"] == "interview"
    assert detail["next_action"] == "Reply with 2-3 time slots"
    assert (detail["history"][-1]["source"], detail["history"][-1]["to_status"]) == (
        "email_reply",
        "interview",
    )
    (reply,) = replies
    assert reply["from_address"] == RECRUITER and "Thursday" in reply["body_text"]
    assert reply["classification"]["category"] == "interview_invite"
    assert reply["classification"]["applied_transition"] is True
    ((history_id,),) = db(migrated_database, "SELECT gmail_history_id FROM oauth_accounts")
    assert history_id == "101"


@respx.mock
def test_an_unsure_reading_asks_the_user_to_confirm(
    app: FastAPI,
    client: TestClient,
    migrated_database: str,
    gmail_settings: Settings,
    tmp_path: Path,
) -> None:
    user_id, user, application, _, _ = _sent_application(
        app, client, migrated_database, gmail_settings, tmp_path
    )
    _reply_in_thread(gmail_message("r-1", text="Hi, thanks. Let's talk at some point."))
    respx.post(AI_URL).mock(return_value=_reading("interview_invite", 0.55))

    result = _poll(app, gmail_settings, user_id)
    waiting = client.get(f"{API}/applications/{application['id']}", headers=user).json()
    (reply,) = client.get(f"{API}/applications/{application['id']}/replies", headers=user).json()
    confirmed = client.post(
        f"{API}/replies/{reply['classification']['id']}/confirm",
        json={"accept": True},
        headers=user,
    ).json()
    after = client.get(f"{API}/applications/{application['id']}", headers=user).json()
    notes = [n["title"] for n in client.get(f"{API}/notifications", headers=user).json()["items"]]

    assert result.to_confirm == 1 and waiting["status"] == "applied"
    assert reply["classification"]["user_confirmed"] is None
    assert confirmed["user_confirmed"] is True and confirmed["applied_transition"] is True
    assert after["status"] == "interview"
    assert any(title.startswith("Confirm: is this an interview invite?") for title in notes)


@respx.mock
def test_a_bounce_marks_the_contact_invalid_and_the_application_failed(
    app: FastAPI,
    client: TestClient,
    migrated_database: str,
    gmail_settings: Settings,
    tmp_path: Path,
) -> None:
    user_id, user, application, contact, draft = _sent_application(
        app, client, migrated_database, gmail_settings, tmp_path
    )
    _reply_in_thread(
        gmail_message(
            "b-1",
            sender="Mail Delivery Subsystem <mailer-daemon@googlemail.com>",
            subject="Delivery Status Notification (Failure)",
            text="Address not found",
        )
    )
    ai = respx.post(AI_URL)
    calls_before = ai.call_count  # the draft used the AI already

    result = _poll(app, gmail_settings, user_id)
    sent = client.get(f"{API}/applications/{application['id']}/email", headers=user).json()
    detail = client.get(f"{API}/applications/{application['id']}", headers=user).json()
    contacts = client.get(f"{API}/contacts", headers=user).json()["items"]

    assert result.bounces == 1 and ai.call_count == calls_before  # no AI for bounces
    assert sent["status"] == "bounced"
    assert detail["status"] == "failed"
    assert [c["verification"] for c in contacts if c["id"] == contact["id"]] == ["invalid"]


@respx.mock
def test_do_not_contact_reply_blocks_the_sender(
    app: FastAPI,
    client: TestClient,
    migrated_database: str,
    gmail_settings: Settings,
    tmp_path: Path,
) -> None:
    user_id, user, application, _, _ = _sent_application(
        app, client, migrated_database, gmail_settings, tmp_path
    )
    _reply_in_thread(gmail_message("r-1", text="Please stop emailing me. Not interested."))
    respx.post(AI_URL).mock(return_value=_reading("rejection", 0.9, ""))

    _poll(app, gmail_settings, user_id)
    blocked = client.get(f"{API}/do-not-contact", headers=user).json()
    detail = client.get(f"{API}/applications/{application['id']}", headers=user).json()

    assert [(b["email"], b["source"]) for b in blocked] == [(RECRUITER, "reply")]
    assert detail["status"] == "rejected"


# ---------- outages: no reply may get lost ----------


def _new_mail(url: str, *message_ids: str) -> None:
    """Later polls: Gmail's history (since id 100) lists these new messages in our thread."""
    db(url, "UPDATE oauth_accounts SET gmail_history_id = '100'")
    added = [
        {"message": {"id": message_id, "threadId": "thread-1", "labelIds": ["INBOX"]}}
        for message_id in message_ids
    ]
    respx.get(HISTORY, params__contains={"startHistoryId": "100"}).mock(
        return_value=httpx.Response(
            200, json={"historyId": "101", "history": [{"messagesAdded": added}]}
        )
    )


def _history_id(url: str) -> str:
    ((history_id,),) = db(url, "SELECT gmail_history_id FROM oauth_accounts")
    return str(history_id)


@respx.mock
def test_a_reply_gmail_could_not_deliver_is_read_on_the_next_poll(
    app: FastAPI,
    client: TestClient,
    migrated_database: str,
    gmail_settings: Settings,
    tmp_path: Path,
) -> None:
    user_id, user, application, _, _ = _sent_application(
        app, client, migrated_database, gmail_settings, tmp_path
    )
    # Old enough for a follow-up: none may be drafted while a reply is still unread.
    db(migrated_database, "UPDATE emails SET sent_at = now() - interval '8 days'")
    _new_mail(migrated_database, "r-1")
    invite = gmail_message("r-1", text="Can we schedule an interview on Thursday?")
    respx.get(f"{MESSAGES}/r-1").mock(
        side_effect=[httpx.Response(503), httpx.Response(200, json=invite)]
    )
    respx.post(AI_URL).mock(return_value=_reading("interview_invite", 0.92))

    with pytest.raises(ExternalServiceError):
        _poll(app, gmail_settings, user_id)
    after_outage = _history_id(migrated_database)
    drafts = client.get(f"{API}/outbox?status=draft", headers=user).json()["items"]
    second = _poll(app, gmail_settings, user_id)
    detail = client.get(f"{API}/applications/{application['id']}", headers=user).json()

    assert after_outage == "100" and drafts == []
    assert second.replies == 1 and _history_id(migrated_database) == "101"
    assert detail["status"] == "interview"


@respx.mock
def test_a_message_deleted_in_gmail_does_not_hold_up_the_next_reply(
    app: FastAPI,
    client: TestClient,
    migrated_database: str,
    gmail_settings: Settings,
    tmp_path: Path,
) -> None:
    user_id, _, _, _, _ = _sent_application(
        app, client, migrated_database, gmail_settings, tmp_path
    )
    _new_mail(migrated_database, "gone", "r-1")
    respx.get(f"{MESSAGES}/gone").mock(return_value=httpx.Response(404))
    respx.get(f"{MESSAGES}/r-1").mock(
        return_value=httpx.Response(200, json=gmail_message("r-1", text="Thanks, noted."))
    )
    respx.post(AI_URL).mock(return_value=_reading("other", 0.9))

    result = _poll(app, gmail_settings, user_id)

    assert result.replies == 1 and result.errors == []
    assert _history_id(migrated_database) == "101"


@respx.mock
def test_a_reply_the_ai_cannot_read_is_kept_and_the_user_is_told(
    app: FastAPI,
    client: TestClient,
    migrated_database: str,
    gmail_settings: Settings,
    tmp_path: Path,
) -> None:
    user_id, user, application, _, _ = _sent_application(
        app, client, migrated_database, gmail_settings, tmp_path
    )
    _reply_in_thread(gmail_message("r-1", text="Can we schedule an interview on Thursday?"))
    respx.post(AI_URL).mock(return_value=httpx.Response(503))

    result = _poll(app, gmail_settings, user_id)
    (reply,) = client.get(f"{API}/applications/{application['id']}/replies", headers=user).json()
    notes = client.get(f"{API}/notifications", headers=user).json()["items"]

    assert result.replies == 1 and result.errors == []
    assert "Thursday" in reply["body_text"] and reply["classification"] is None
    (note,) = [n for n in notes if n["type"] == "reply_received"]
    assert note["title"].startswith("New reply:")
    assert note["link"] == f"/applications/{application['id']}"


@respx.mock
def test_one_broken_reply_is_reported_and_the_next_one_is_still_read(
    app: FastAPI,
    client: TestClient,
    migrated_database: str,
    gmail_settings: Settings,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    user_id, user, application, _, _ = _sent_application(
        app, client, migrated_database, gmail_settings, tmp_path
    )
    _new_mail(migrated_database, "bad", "r-1")
    for message_id in ("bad", "r-1"):
        respx.get(f"{MESSAGES}/{message_id}").mock(
            return_value=httpx.Response(200, json=gmail_message(message_id, text="An interview?"))
        )
    respx.post(AI_URL).mock(return_value=_reading("interview_invite", 0.92))
    handle = ReplyTracker.handle

    async def sometimes_broken(self, original, message, result):  # type: ignore[no-untyped-def]
        if message.message_id == "bad":
            raise RuntimeError("boom")
        return await handle(self, original, message, result)

    monkeypatch.setattr(ReplyTracker, "handle", sometimes_broken)

    result = _poll(app, gmail_settings, user_id)
    detail = client.get(f"{API}/applications/{application['id']}", headers=user).json()
    notes = [n["title"] for n in client.get(f"{API}/notifications", headers=user).json()["items"]]

    assert result.replies == 1 and len(result.errors) == 1
    assert detail["status"] == "interview"
    assert "A reply could not be processed" in notes
    assert _history_id(migrated_database) == "101"


# ---------- follow-ups and no-response ----------


@respx.mock
def test_follow_up_is_drafted_sent_in_the_thread_and_cancelled_by_a_reply(
    app: FastAPI,
    client: TestClient,
    migrated_database: str,
    gmail_settings: Settings,
    tmp_path: Path,
) -> None:
    user_id, user, application, _, _ = _sent_application(
        app, client, migrated_database, gmail_settings, tmp_path
    )
    db(migrated_database, "UPDATE emails SET sent_at = now() - interval '8 days'")
    respx.get(f"{THREADS}/thread-1").mock(
        return_value=httpx.Response(
            200, json={"messages": [{"id": "msg-1", "threadId": "thread-1", "labelIds": ["SENT"]}]}
        )
    )
    respx.post(AI_URL).mock(
        return_value=chat_response(
            {
                "paragraphs": [
                    "I wanted to follow up on my application for the React Native Developer 1 "
                    "role. I am still very interested and happy to share anything else you need."
                ]
            }
        )
    )

    result = _poll(app, gmail_settings, user_id)
    drafts = client.get(f"{API}/outbox?status=draft", headers=user).json()["items"]
    (follow_up,) = drafts
    approved = client.post(f"{API}/emails/{follow_up['id']}/approve", headers=user).json()
    sends = _pending_tasks(app, "email_send")
    route = respx.post(SENT_URL).mock(
        return_value=httpx.Response(200, json={"id": "msg-2", "threadId": "thread-1"})
    )
    respx.get(f"{MESSAGES}/msg-2").mock(
        return_value=httpx.Response(200, json={"payload": {"headers": []}})
    )
    assert _work(app, gmail_settings, sends[-1], tmp_path) is Outcome.SUCCEEDED

    assert result.follow_ups == 1
    assert follow_up["email_type"] == "follow_up_1" and follow_up["subject"].startswith("Re: ")
    assert follow_up["body_text"].startswith("Dear Priya,") and follow_up["attachments"] == []
    assert approved["status"] == "queued"
    request = route.calls[-1].request
    assert request.url.params["uploadType"] == "multipart"
    assert b'{"threadId": "thread-1"}' in request.content
    raw = request.content.split(b"Content-Type: message/rfc822\r\n\r\n", 1)[1]
    sent = email.message_from_bytes(raw, policy=policy.default)
    assert sent["In-Reply-To"] == "<real-1@mail.gmail.com>"
    detail = client.get(f"{API}/applications/{application['id']}", headers=user).json()
    assert detail["status"] == "applied"  # a follow-up never changes the status
    # Only one follow-up, even on the next poll.
    respx.get(f"{HISTORY}").mock(return_value=httpx.Response(200, json={"historyId": "102"}))
    assert _poll(app, gmail_settings, user_id).follow_ups == 0


@respx.mock
def test_a_reply_cancels_a_pending_follow_up_and_no_response_after_the_limit(
    app: FastAPI,
    client: TestClient,
    migrated_database: str,
    gmail_settings: Settings,
    tmp_path: Path,
) -> None:
    user_id, user, application, _, _ = _sent_application(
        app, client, migrated_database, gmail_settings, tmp_path
    )
    client.patch(
        f"{API}/users/me/settings", json={"follow_up_days": 0, "no_response_days": 21}, headers=user
    )
    db(migrated_database, "UPDATE emails SET sent_at = now() - interval '22 days'")
    respx.get(f"{THREADS}/thread-1").mock(return_value=httpx.Response(200, json={"messages": []}))

    result = _poll(app, gmail_settings, user_id)
    detail = client.get(f"{API}/applications/{application['id']}", headers=user).json()

    assert result.no_response == 1 and result.follow_ups == 0
    assert detail["status"] == "no_response"
    assert detail["history"][-1]["source"] == "system"


# ---------- automation ----------


ABC_PARAGRAPHS = [
    p.replace("React Native Developer 1", "React Native Developer").replace(
        "Company 1", "ABC Technologies"
    )
    for p in EMAIL_PARAGRAPHS
]


@respx.mock
def test_automate_saved_jobs_uses_jobs_with_an_approved_contact(
    app: FastAPI,
    client: TestClient,
    migrated_database: str,
    gmail_settings: Settings,
    tmp_path: Path,
) -> None:
    user_id, user = _setup(app, client, migrated_database, gmail_settings, tmp_path)
    _connect_gmail(client, user)
    client.patch(
        f"{API}/users/me/settings",
        json={
            "automation_min_score": 50,
            "automation_tailor": False,
            "automation_cover_letter": False,
        },
        headers=user,
    )
    run = _search_and_run(
        app, client, gmail_settings, tmp_path, user, FakeJobSource([make_job(1, description=JD)])
    )
    job_id = run["jobs"][0]["id"]
    nothing = client.post(f"{API}/automation/run", headers=user)
    before = client.get(f"{API}/automation", headers=user).json()
    client.post(
        f"{API}/contacts",
        json={"email": "priya1@acme.com", "name": "Priya Sharma", "job_id": job_id},
        headers=user,
    )
    ready = client.get(f"{API}/automation", headers=user).json()
    settings_url = f"{API}/users/me/settings"
    client.patch(settings_url, json={"hidden_companies": ["company 1"]}, headers=user)
    hidden = client.post(f"{API}/automation/run", headers=user)
    assert hidden.json()["error"]["code"] == "NOTHING_TO_AUTOMATE"
    client.patch(settings_url, json={"hidden_companies": []}, headers=user)
    respx.post(AI_URL).side_effect = [
        chat_response(MATCH),
        chat_response({"subject": "Application", "paragraphs": EMAIL_PARAGRAPHS}),
    ]

    task_id = client.post(f"{API}/automation/run", headers=user).json()["task_id"]
    posts = FakePosts([_post(1, HIRING)])
    assert _work(app, gmail_settings, task_id, tmp_path, post_source=posts) is Outcome.SUCCEEDED
    after = client.get(f"{API}/automation", headers=user).json()
    (queued,) = client.get(f"{API}/outbox?status=draft", headers=user).json()["items"]
    again = client.post(f"{API}/automation/run", headers=user)

    assert nothing.json()["error"]["code"] == "NOTHING_TO_AUTOMATE"
    assert (before["saved_ready"], ready["saved_ready"], after["saved_ready"]) == (0, 1, 0)
    result = after["last_run"]["result"]
    assert (result["scored"], result["prepared"]) == (1, 1)
    assert posts.queries == []  # the pipeline never calls Apify
    assert queued["contact"]["approval"] == "approved"
    assert queued["application"]["job_title"] == "React Native Developer 1"
    assert again.json()["error"]["code"] == "NOTHING_TO_AUTOMATE"  # it has an application now


@respx.mock
def test_jobs_scored_below_the_minimum_are_not_counted_as_ready(
    app: FastAPI,
    client: TestClient,
    migrated_database: str,
    gmail_settings: Settings,
    tmp_path: Path,
) -> None:
    """Regression (2026-10-13): the button said "(2)" while every run prepared 0, because
    both jobs had already scored below the minimum."""
    user_id, user = _setup(app, client, migrated_database, gmail_settings, tmp_path)
    _connect_gmail(client, user)
    settings_url = f"{API}/users/me/settings"
    client.patch(settings_url, json={"automation_min_score": 90}, headers=user)  # MATCH = 79
    run = _search_and_run(
        app, client, gmail_settings, tmp_path, user, FakeJobSource([make_job(1, description=JD)])
    )
    client.post(
        f"{API}/contacts",
        json={"email": "priya1@acme.com", "name": "Priya", "job_id": run["jobs"][0]["id"]},
        headers=user,
    )
    respx.post(AI_URL).side_effect = [chat_response(MATCH)]
    task_id = client.post(f"{API}/automation/run", headers=user).json()["task_id"]
    assert _work(app, gmail_settings, task_id, tmp_path) is Outcome.SUCCEEDED

    after = client.get(f"{API}/automation", headers=user).json()
    again = client.post(f"{API}/automation/run", headers=user)
    client.patch(settings_url, json={"automation_min_score": 70}, headers=user)
    lowered = client.get(f"{API}/automation", headers=user).json()

    assert after["last_run"]["result"]["below_minimum"] == 1
    assert (after["saved_ready"], after["below_minimum"], after["min_score"]) == (0, 1, 90)
    assert again.json()["error"]["code"] == "NOTHING_TO_AUTOMATE"
    assert (lowered["saved_ready"], lowered["below_minimum"]) == (1, 0)  # counts again


@respx.mock
def test_apply_pipeline_runs_daily_at_the_users_hour(
    app: FastAPI,
    client: TestClient,
    migrated_database: str,
    gmail_settings: Settings,
    tmp_path: Path,
) -> None:
    """Phase 20: switched on → once a day at the user's local hour, only when a job is ready."""
    user_id, user = _setup(app, client, migrated_database, gmail_settings, tmp_path)
    _connect_gmail(client, user)
    client.put(
        f"{API}/users/me/profile", json={"links": {}, "timezone": "Asia/Kolkata"}, headers=user
    )
    client.patch(
        f"{API}/users/me/settings",
        json={"automation_enabled": True, "automation_hour": 10},
        headers=user,
    )

    def tick(now: datetime) -> list[str]:
        async def go() -> list[str]:
            dispatcher = RecordingDispatcher()
            engine = create_engine(gmail_settings)
            async with create_session_factory(engine)() as session:
                await dispatch_automations(session, gmail_settings, dispatcher, now)
            await engine.dispose()
            return [kind for _, kind in dispatcher.sent]

        return asyncio.run(go())

    # 10:00 IST on 2026-10-01 is 04:30 UTC.
    assert tick(datetime(2026, 10, 1, 4, 35, tzinfo=UTC)) == []  # nothing ready: no run
    run = _search_and_run(
        app, client, gmail_settings, tmp_path, user, FakeJobSource([make_job(1, description=JD)])
    )
    client.post(
        f"{API}/contacts",
        json={"email": "priya1@acme.com", "name": "Priya", "job_id": run["jobs"][0]["id"]},
        headers=user,
    )
    assert tick(datetime(2026, 10, 1, 4, 25, tzinfo=UTC)) == []  # before the hour
    assert tick(datetime(2026, 10, 1, 4, 35, tzinfo=UTC)) == ["automation_run"]
    db(
        migrated_database,
        "UPDATE user_settings SET automation_last_run_at = :t WHERE user_id = :u",
        t=datetime(2026, 10, 1, 5, 0, tzinfo=UTC),
        u=user_id,
    )
    db(migrated_database, "UPDATE tasks SET status = 'succeeded'")
    assert tick(datetime(2026, 10, 1, 9, 0, tzinfo=UTC)) == []  # once a day
    assert tick(datetime(2026, 10, 2, 4, 35, tzinfo=UTC)) == ["automation_run"]  # next day
