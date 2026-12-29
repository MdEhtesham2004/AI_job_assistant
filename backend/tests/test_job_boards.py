"""Phase 27: companies' own public job boards (Greenhouse, Lever)."""

import asyncio
import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import httpx
import pytest
import respx
from fakeredis.aioredis import FakeRedis
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.db.session import create_engine, create_session_factory
from app.domain.jobs import india_city, is_india, title_keywords
from app.integrations.job_boards import Board
from app.services import job_boards
from tests.fakes import FakeJobSource, make_job
from tests.helpers import db, make_user
from tests.test_jobs import _search_and_run

GREENHOUSE = "https://boards-api.greenhouse.io/v1/boards/acme/jobs"
LEVER = "https://api.lever.co/v0/postings/globex"


def _ago(days: int) -> datetime:
    return datetime.now(UTC) - timedelta(days=days)


def _greenhouse(n: int, title: str, location: str = "Bengaluru", days: int = 1) -> dict[str, Any]:
    return {
        "id": n,
        "title": title,
        "location": {"name": location},
        "content": "&lt;p&gt;You need 4+ years of experience with React Native.&lt;/p&gt;",
        "absolute_url": f"https://acme.example/jobs/{n}",
        "first_published": _ago(days).isoformat(),
    }


def _lever(n: str, title: str, country: str = "IN", location: str = "Pune") -> dict[str, Any]:
    return {
        "id": n,
        "text": title,
        "country": country,
        "categories": {"location": location, "commitment": "Full-time"},
        "workplaceType": "remote",
        "descriptionPlain": "About us",
        "lists": [{"text": "Requirements", "content": "<li>Python</li>"}],
        "hostedUrl": f"https://jobs.lever.co/globex/{n}",
        "createdAt": int(_ago(2).timestamp() * 1000),
    }


@pytest.fixture(autouse=True)
def two_boards(monkeypatch: pytest.MonkeyPatch) -> None:
    boards = (Board("greenhouse", "acme", "Acme"), Board("lever", "globex", "Globex"))
    monkeypatch.setattr(job_boards, "BOARDS", boards)
    monkeypatch.setattr(job_boards, "PAUSE_SECONDS", 0)


def _refresh(
    settings: Settings, acme: httpx.Response | Exception, globex: httpx.Response | Exception
) -> dict[str, Any]:
    """One nightly run with these two answers."""

    async def go() -> dict[str, Any]:
        engine, redis = create_engine(settings), FakeRedis(decode_responses=True)
        with respx.mock(assert_all_called=False) as router:
            for url, answer in ((GREENHOUSE, acme), (LEVER, globex)):
                if isinstance(answer, Exception):
                    router.get(url__startswith=url).mock(side_effect=answer)
                else:
                    router.get(url__startswith=url).mock(return_value=answer)
            async with create_session_factory(engine)() as session:
                summary = await job_boards.refresh_boards(session, settings, redis)
        assert json.loads(await redis.get(job_boards.LAST_RUN_KEY)) == summary
        await engine.dispose()
        return summary

    return asyncio.run(go())


def _acme(*items: dict[str, Any]) -> httpx.Response:
    return httpx.Response(200, json={"jobs": list(items)})


def _globex(*items: dict[str, Any]) -> httpx.Response:
    return httpx.Response(200, json=list(items))


def _counts(summary: dict[str, Any]) -> tuple[Any, ...]:
    return tuple(summary[key] for key in ("failed", "jobs", "added", "closed"))


STATUS = "SELECT title, status FROM jobs ORDER BY title"


def test_places_and_title_words() -> None:
    assert india_city("Remote - Bangalore, KA") == "Bengaluru"
    assert is_india("Remote, India") and is_india("Gurgaon")
    assert not is_india("Indiana, US") and not is_india("Indianapolis") and not is_india(None)
    assert title_keywords("React Native Developer") == "React Native"
    assert title_keywords("Developer") == "Developer"  # nothing else to look for


def test_boards_are_stored_with_only_their_jobs_in_india(
    migrated_database: str, settings: Settings
) -> None:
    summary = _refresh(
        settings,
        _acme(_greenhouse(1, "React Native  Engineer"), _greenhouse(2, "Sales", "Indiana, US")),
        _globex(_lever("a", "Python Developer"), _lever("b", "Recruiter", "US", "Austin")),
    )

    assert _counts(summary) == ([], 2, 2, 0)
    rows = db(
        migrated_database,
        "SELECT external_id, title, company, location, city, is_remote, source, years_min"
        " FROM jobs ORDER BY title DESC",
    )
    assert rows == [
        ("greenhouse:acme:1", "React Native Engineer", "Acme", "Bengaluru, India", "Bengaluru")
        + (False, "company_board", 4),
        ("lever:globex:a", "Python Developer", "Globex", "Pune, India", "Pune")
        + (True, "company_board", None),
    ]
    text = db(migrated_database, "SELECT description FROM jobs WHERE company = 'Globex'")[0][0]
    assert "About us" in text and "Requirements" in text and "Python" in text


def test_a_removed_job_closes_and_returns_when_listed_again(
    migrated_database: str, settings: Settings
) -> None:
    one, two = _greenhouse(1, "One"), _greenhouse(2, "Two")
    globex = _globex(_lever("a", "Three"))
    _refresh(settings, _acme(one, two), globex)

    assert _counts(_refresh(settings, _acme(one), globex)) == ([], 2, 0, 1)
    assert db(migrated_database, STATUS) == [
        ("One", "active"),
        ("Three", "active"),  # the other board is not touched
        ("Two", "expired"),
    ]
    assert _counts(_refresh(settings, _acme(one, two), globex)) == ([], 3, 0, 0)
    assert ("Two", "active") in db(migrated_database, STATUS)


@pytest.mark.parametrize(
    "answer",
    [
        httpx.Response(500),
        httpx.Response(200, json={"jobs": []}),  # a moved board
        httpx.Response(200, json={"other": 1}),
        httpx.Response(200, text="<html>"),
        httpx.ConnectError("down"),
    ],
)
def test_a_failed_or_empty_board_closes_nothing_and_does_not_stop_the_others(
    migrated_database: str, settings: Settings, answer: httpx.Response | Exception
) -> None:
    _refresh(settings, _acme(_greenhouse(1, "One")), _globex(_lever("a", "Three")))

    summary = _refresh(settings, answer, _globex(_lever("b", "Four")))

    assert _counts(summary) == (["Acme"], 1, 1, 1)
    assert db(migrated_database, STATUS) == [
        ("Four", "active"),
        ("One", "active"),
        ("Three", "expired"),
    ]


def test_search_adds_board_jobs_but_still_asks_jsearch(
    app: FastAPI, client: TestClient, migrated_database: str, settings: Settings, tmp_path: Path
) -> None:
    catalog = settings.model_copy(update={"job_catalog_min_results": 3})
    _, user = make_user(client, migrated_database, "a@example.com")
    same = {"company": "Acme", "location": "Bengaluru, India", "city": "Bengaluru"}
    _refresh(
        settings,
        _acme(
            _greenhouse(1, "React Native Engineer"),
            _greenhouse(2, "Senior React Native Engineer", days=60),
            _greenhouse(3, "Lead React Native Engineer"),
            _greenhouse(4, "Product Designer"),  # names React Native only in its text
        ),
        _globex(_lever("a", "React Native Developer")),  # Pune
    )
    # JSearch returns one of the board's jobs too.
    source = FakeJobSource([make_job(1, title="React Native Engineer", **same)])

    def titles(**body: object) -> list[str]:
        body = {"keywords": "react native developer", "location": "Bangalore", **body}
        run = _search_and_run(app, client, catalog, tmp_path, user, source, **body)
        assert not run["query"].get("from_catalog")
        return sorted(job["title"] for job in run["jobs"])

    week = titles()
    assert week == ["Lead React Native Engineer", "React Native Engineer"]
    assert "Senior React Native Engineer" in titles(date_posted="all")  # 60 days old, still open
    assert len(source.queries) == 2  # enough board jobs, JSearch was asked all the same
