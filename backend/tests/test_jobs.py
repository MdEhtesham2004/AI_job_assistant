"""Phase 8 over HTTP + worker: job search, dedupe, job list, saved searches, scheduler."""

import asyncio
import uuid
from datetime import UTC, datetime
from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.core.errors import ExternalServiceError
from app.db.session import create_engine, create_session_factory
from app.integrations.jsearch import JobSourceConfigError
from app.services.job_catalog import expire_unseen_jobs
from app.services.saved_searches import dispatch_due_searches
from app.services.tasks import RecordingDispatcher
from app.workers.runner import Outcome, run_task
from tests.fakes import FakeJobSource, fake_services, make_job
from tests.helpers import db, make_user, set_platform

API = "/api/v1/jobs"
SAVED = "/api/v1/saved-searches"


def _work(
    app: FastAPI, settings: Settings, task_id: str, tmp_path: Path, source: FakeJobSource
) -> Outcome:
    async def go() -> Outcome:
        engine = create_engine(settings)
        services = fake_services(settings, tmp_path, storage=app.state.storage, job_source=source)
        result = await run_task(
            uuid.UUID(task_id),
            settings,
            services=services,
            session_factory=create_session_factory(engine),
        )
        await engine.dispose()
        return result.outcome

    return asyncio.run(go())


def _search(client: TestClient, headers: dict[str, str], **body: object) -> dict:
    response = client.post(
        f"{API}/search", json={"keywords": "React Native", **body}, headers=headers
    )
    assert response.status_code == 202, response.text
    return response.json()


def _search_and_run(
    app: FastAPI,
    client: TestClient,
    settings: Settings,
    tmp_path: Path,
    headers: dict[str, str],
    source: FakeJobSource,
    **body: object,
) -> dict:
    started = _search(client, headers, **body)
    assert _work(app, settings, started["task_id"], tmp_path, source) is Outcome.SUCCEEDED
    return client.get(f"{API}/searches/{started['run_id']}", headers=headers).json()


# ---------- search ----------


def test_search_is_queued_with_its_parameters(
    app: FastAPI, client: TestClient, migrated_database: str
) -> None:
    _, user = make_user(client, migrated_database, "a@example.com")

    started = _search(
        client, user, location=" Hyderabad ", experience="under_3_years_experience", country="IN"
    )

    run = client.get(f"{API}/searches/{started['run_id']}", headers=user).json()
    assert run["status"] == "queued"
    assert run["task_id"] == started["task_id"]
    assert run["query"]["location"] == "Hyderabad"
    assert run["query"]["country"] == "in"
    assert run["query"]["num_pages"] == 1
    assert app.state.dispatcher.sent == [(uuid.UUID(started["task_id"]), "job_search")]


def test_search_stores_jobs_and_rerun_creates_no_duplicates(
    app: FastAPI, client: TestClient, migrated_database: str, settings: Settings, tmp_path: Path
) -> None:
    _, user = make_user(client, migrated_database, "a@example.com")
    source = FakeJobSource([make_job(1), make_job(2), make_job(3)])

    first = _search_and_run(app, client, settings, tmp_path, user, source, location="Hyderabad")
    second = _search_and_run(app, client, settings, tmp_path, user, source, location="Hyderabad")

    assert source.queries[0].text() == "React Native in Hyderabad"
    assert (first["status"], first["results_count"], first["new_jobs_count"]) == ("succeeded", 3, 3)
    assert (second["results_count"], second["new_jobs_count"]) == (3, 0)
    assert [job["title"] for job in second["jobs"]] == [
        "React Native Developer 1",
        "React Native Developer 2",
        "React Native Developer 3",
    ]
    assert client.get(API, headers=user).json()["total"] == 3
    (count,) = db(migrated_database, "SELECT count(*) FROM jobs")[0]
    assert count == 3


def test_jobs_no_search_returned_for_30_days_expire_and_come_back(
    app: FastAPI, client: TestClient, migrated_database: str, settings: Settings, tmp_path: Path
) -> None:
    _, user = make_user(client, migrated_database, "a@example.com")
    source = FakeJobSource([make_job(1), make_job(2), make_job(3)])
    _search_and_run(app, client, settings, tmp_path, user, source)
    old = "now() - interval '31 days'"
    db(
        migrated_database,
        f"UPDATE jobs SET last_seen_at = {old} WHERE title LIKE '% 1' OR title LIKE '% 3'",
    )
    db(
        migrated_database, "UPDATE jobs SET source = 'manual' WHERE title LIKE '% 3'"
    )  # never expires

    async def expire() -> int:
        engine = create_engine(settings)
        async with create_session_factory(engine)() as session:
            count = await expire_unseen_jobs(session, datetime.now(UTC))
        await engine.dispose()
        return count

    assert asyncio.run(expire()) == 1
    status = "SELECT right(title, 1), status FROM jobs ORDER BY title"
    assert db(migrated_database, status) == [("1", "expired"), ("2", "active"), ("3", "active")]
    listed = client.get(API, headers=user).json()
    assert listed["total"] == 3  # still in the user's list, marked expired
    assert sorted((j["title"][-1], j["expired"]) for j in listed["items"]) == [
        ("1", True),
        ("2", False),
        ("3", False),
    ]

    _search_and_run(app, client, settings, tmp_path, user, FakeJobSource([make_job(1)]))
    assert db(migrated_database, status)[0] == ("1", "active")


def test_same_job_from_another_listing_is_linked_as_duplicate(
    app: FastAPI, client: TestClient, migrated_database: str, settings: Settings, tmp_path: Path
) -> None:
    _, user = make_user(client, migrated_database, "a@example.com")
    original = make_job(1)
    repost = make_job(99, title="REACT NATIVE  developer 1", company="company 1")  # other id

    run = _search_and_run(app, client, settings, tmp_path, user, FakeJobSource([original, repost]))

    assert run["results_count"] == 1
    rows = db(
        migrated_database,
        "SELECT external_id, status, duplicate_of_id IS NOT NULL FROM jobs ORDER BY external_id",
    )
    assert rows == [("jsearch-1", "active", False), ("jsearch-99", "duplicate", True)]
    assert client.get(API, headers=user).json()["total"] == 1


def test_jobs_are_shared_but_each_user_has_their_own_list(
    app: FastAPI, client: TestClient, migrated_database: str, settings: Settings, tmp_path: Path
) -> None:
    _, alice = make_user(client, migrated_database, "alice@example.com")
    _, bob = make_user(client, migrated_database, "bob@example.com")
    source = FakeJobSource([make_job(1)])

    alice_run = _search_and_run(app, client, settings, tmp_path, alice, source)
    bob_run = _search_and_run(app, client, settings, tmp_path, bob, source)
    job_id = alice_run["jobs"][0]["id"]

    assert bob_run["new_jobs_count"] == 1  # new for Bob even though the job already existed
    assert bob_run["jobs"][0]["id"] == job_id  # stored once
    client.patch(f"{API}/{job_id}", json={"state": "skipped", "notes": "Alice only"}, headers=alice)
    bob_view = client.get(f"{API}/{job_id}", headers=bob).json()
    assert bob_view["state"] == "new" and bob_view["notes"] is None
    assert client.get(f"{API}/searches/{alice_run['id']}", headers=bob).status_code == 404
    assert client.get(f"{API}/searches", headers=bob).json()[0]["id"] == bob_run["id"]


def test_source_failure_marks_the_run_failed(
    app: FastAPI, client: TestClient, migrated_database: str, settings: Settings, tmp_path: Path
) -> None:
    _, user = make_user(client, migrated_database, "a@example.com")
    started = _search(client, user)
    source = FakeJobSource(
        error=JobSourceConfigError("JSearch quota reached.", code="JSEARCH_QUOTA")
    )

    assert _work(app, settings, started["task_id"], tmp_path, source) is Outcome.FAILED

    run = client.get(f"{API}/searches/{started['run_id']}", headers=user).json()
    assert run["status"] == "failed"
    assert run["error"] == "JSearch quota reached."


def test_temporary_source_outage_is_retried(
    app: FastAPI, client: TestClient, migrated_database: str, settings: Settings, tmp_path: Path
) -> None:
    _, user = make_user(client, migrated_database, "a@example.com")
    started = _search(client, user)
    source = FakeJobSource(error=ExternalServiceError("JSearch is unreachable."))

    assert _work(app, settings, started["task_id"], tmp_path, source) is Outcome.RETRY
    assert (
        client.get(f"{API}/searches/{started['run_id']}", headers=user).json()["status"]
        == "running"
    )


def test_search_request_is_validated(client: TestClient, migrated_database: str) -> None:
    _, user = make_user(client, migrated_database, "a@example.com")

    assert client.post(f"{API}/search", json={"keywords": "x"}, headers=user).status_code == 422
    bad_country = {"keywords": "React", "country": "india"}
    assert client.post(f"{API}/search", json=bad_country, headers=user).status_code == 422
    bad_experience = {"keywords": "React", "experience": "lots"}
    assert client.post(f"{API}/search", json=bad_experience, headers=user).status_code == 422


# ---------- job list ----------


def test_filters_and_sorting(
    app: FastAPI, client: TestClient, migrated_database: str, settings: Settings, tmp_path: Path
) -> None:
    _, user = make_user(client, migrated_database, "a@example.com")
    jobs = [
        make_job(1, company="Zeta", location="Pune, IN", city="Pune"),
        make_job(2, company="Alpha", is_remote=True),
        make_job(10, company="Beta", title="Flutter Developer"),
        make_job(11, company="Gamma"),
    ]
    run = _search_and_run(app, client, settings, tmp_path, user, FakeJobSource(jobs))
    ids = {job["company"]: job["id"] for job in run["jobs"]}
    client.patch(f"{API}/{ids['Gamma']}", json={"state": "archived"}, headers=user)

    def companies(query: str = "") -> list[str]:
        body = client.get(f"{API}?{query}", headers=user).json()
        return [job["company"] for job in body["items"]]

    assert companies() == ["Zeta", "Alpha", "Beta"]  # newest posting first
    assert companies("sort=company") == ["Alpha", "Beta", "Zeta"]
    assert companies("q=flutter") == ["Beta"]
    assert companies("q=%25") == []  # LIKE wildcards are literal
    assert companies("location=pune") == ["Zeta"]
    assert companies("remote_only=true") == ["Alpha"]
    assert companies("posted_within_days=3") == ["Zeta", "Alpha"]

    client.patch(f"{API}/{ids['Zeta']}", json={"state": "skipped"}, headers=user)
    client.patch(f"{API}/{ids['Alpha']}", json={"state": "saved"}, headers=user)
    assert companies() == ["Alpha", "Beta"]  # skipped jobs leave the main list
    assert companies("state=skipped") == ["Zeta", "Gamma"]  # "Hidden": archived ones too
    assert companies("state=saved") == ["Alpha"]
    counts = client.get(f"{API}/counts", headers=user).json()
    assert (counts["new"], counts["saved"], counts["skipped"]) == (1, 1, 1)

    page = client.get(f"{API}?page=2&page_size=1", headers=user).json()
    assert (page["total"], len(page["items"])) == (2, 1)


def test_jobs_are_grouped_by_search_keywords(
    app: FastAPI, client: TestClient, migrated_database: str, settings: Settings, tmp_path: Path
) -> None:
    _, user = make_user(client, migrated_database, "a@example.com")
    _, stranger = make_user(client, migrated_database, "b@example.com")

    def search(headers: dict[str, str], keywords: str, city: str, *numbers: int) -> dict:
        jobs = [make_job(n, company=f"C{n}") for n in numbers]
        source = FakeJobSource(jobs)
        body = {"keywords": keywords, "location": city, "fresh": True}
        return _search_and_run(app, client, settings, tmp_path, headers, source, **body)

    run = search(user, "React Native", "Pune", 1, 2)
    search(user, " react  native ", "Delhi", 2, 3)  # the same group
    search(user, "Python", "Pune", 3)  # job 3 is in both groups
    search(stranger, "Secret Search", "Pune", 1)
    search(user, "Gone", "Pune", 4)
    db(migrated_database, "DELETE FROM job_search_runs WHERE query->>'keywords' = 'Gone'")

    def groups(query: str = "") -> tuple[dict[str, int], int, int]:
        body = client.get(f"{API}/keywords?{query}", headers=user).json()
        found = {g["keyword"].lower(): g["count"] for g in body["groups"]}
        return found, body["other"], body["total"]

    def companies(query: str) -> list[str]:
        body = client.get(f"{API}?sort=company&{query}", headers=user).json()
        return [job["company"] for job in body["items"]]

    assert groups() == ({"react native": 3, "python": 1}, 1, 4)
    assert companies("keyword=REACT native") == ["C1", "C2", "C3"]
    assert companies("keyword=python") == ["C3"]
    assert companies("keyword=-") == ["C4"]
    assert companies("keyword=secret search") == []  # another user's search
    export = client.get(f"{API}/export.csv?keyword=python", headers=user).content.decode()
    assert "C3" in export and "C1" not in export

    # The numbers follow the tab and the filters, not the chosen group.
    ids = {job["company"]: job["id"] for job in run["jobs"]}
    client.patch(f"{API}/{ids['C1']}", json={"state": "skipped"}, headers=user)
    assert groups("keyword=python") == ({"react native": 2, "python": 1}, 1, 3)
    assert groups("state=skipped") == ({"react native": 1}, 0, 1)
    assert groups("q=C3") == ({"react native": 1, "python": 1}, 0, 1)


def test_experience_filter_keeps_jobs_that_do_not_say(
    app: FastAPI, client: TestClient, migrated_database: str, settings: Settings, tmp_path: Path
) -> None:
    _, user = make_user(client, migrated_database, "a@example.com")
    jobs = [
        make_job(1, company="Senior", description="Needs 8+ years of experience"),
        make_job(2, company="Mid", description="Needs 3-5 years of experience"),
        make_job(3, company="Silent", description="Build apps"),
    ]
    source = FakeJobSource(jobs)
    run = _search_and_run(app, client, settings, tmp_path, user, source)
    asked = {j["company"]: (j["years_min"], j["years_max"]) for j in run["jobs"]}
    assert asked == {"Senior": (8, None), "Mid": (3, 5), "Silent": (None, None)}

    def companies(query: str) -> list[str]:
        body = client.get(f"{API}?{query}", headers=user).json()
        return [job["company"] for job in body["items"]]

    assert companies("max_years=3") == ["Mid", "Silent"]
    assert companies("max_years=2") == ["Silent"]
    assert companies("max_years=8") == ["Senior", "Mid", "Silent"]
    export = client.get(f"{API}/export.csv?max_years=3", headers=user).content.decode()
    assert "3–5 yrs" in export and "Senior" not in export

    # Your own pasted description decides for you; removing it brings the shared one back.
    ids = {job["company"]: job["id"] for job in run["jobs"]}
    pasted = client.patch(
        f"{API}/{ids['Senior']}", json={"description": "1-2 years of experience"}, headers=user
    ).json()
    assert (pasted["years_min"], pasted["years_max"]) == (1, 2)
    assert companies("max_years=2") == ["Senior", "Silent"]
    client.patch(f"{API}/{ids['Senior']}", json={"description": ""}, headers=user)
    assert companies("max_years=2") == ["Silent"]

    # A longer description from a later search updates the number.
    jobs[2] = make_job(3, company="Silent", description="Build apps. 6+ years of experience")
    _search_and_run(app, client, settings, tmp_path, user, source)
    assert companies("max_years=2") == []


def test_pasted_description_makes_a_partial_job_usable(
    app: FastAPI, client: TestClient, migrated_database: str, settings: Settings, tmp_path: Path
) -> None:
    _, user = make_user(client, migrated_database, "a@example.com")
    run = _search_and_run(
        app, client, settings, tmp_path, user, FakeJobSource([make_job(1, description="Apply now")])
    )
    job_id = run["jobs"][0]["id"]
    assert run["jobs"][0]["description_quality"] == "missing"

    pasted = client.patch(
        f"{API}/{job_id}",
        json={"description": "Responsibilities: build apps. Requirements: React. " * 20},
        headers=user,
    ).json()

    assert pasted["description_quality"] == "complete"
    assert pasted["has_own_description"] is True
    cleared = client.patch(f"{API}/{job_id}", json={"description": ""}, headers=user).json()
    assert cleared["description"] == "Apply now"
    assert cleared["description_quality"] == "missing"


def test_fetch_description_preconditions(
    app: FastAPI, client: TestClient, migrated_database: str, settings: Settings, tmp_path: Path
) -> None:
    _, user = make_user(client, migrated_database, "a@example.com")
    jobs = [
        make_job(1),
        make_job(2, description="short"),
        make_job(3, apply_url=None, description=""),
    ]
    run = _search_and_run(app, client, settings, tmp_path, user, FakeJobSource(jobs))
    by_title = {job["title"][-1]: job["id"] for job in run["jobs"]}

    complete = client.post(f"{API}/{by_title['1']}/fetch-description", headers=user)
    no_link = client.post(f"{API}/{by_title['3']}/fetch-description", headers=user)
    first = client.post(f"{API}/{by_title['2']}/fetch-description", headers=user)
    again = client.post(f"{API}/{by_title['2']}/fetch-description", headers=user)

    assert complete.json()["error"]["code"] == "ALREADY_COMPLETE"
    assert no_link.json()["error"]["code"] == "NO_APPLY_URL"
    assert first.status_code == 202 and first.json() == again.json()  # no duplicate task
    detail = client.get(f"{API}/{by_title['2']}", headers=user).json()
    assert [t["type"] for t in detail["active_tasks"]] == ["job_fetch_page"]


def test_unknown_jobs_are_404(client: TestClient, migrated_database: str) -> None:
    _, user = make_user(client, migrated_database, "a@example.com")
    missing = uuid.uuid4()

    assert client.get(f"{API}/{missing}", headers=user).status_code == 404
    assert (
        client.patch(f"{API}/{missing}", json={"state": "saved"}, headers=user).status_code == 404
    )
    assert client.get(f"{API}/searches/{missing}", headers=user).status_code == 404


def test_suggested_roles_come_from_the_active_resume(
    client: TestClient, migrated_database: str
) -> None:
    user_id, user = make_user(client, migrated_database, "a@example.com")

    empty = client.get(f"{API}/suggested-roles", headers=user).json()
    assert empty["roles"] == [] and "Upload a resume" in empty["hint"]

    client.put(
        "/api/v1/users/me/profile",
        json={"location": "Hyderabad", "links": {}, "timezone": "Asia/Kolkata"},
        headers=user,
    )
    db(migrated_database, "INSERT INTO resumes (user_id) VALUES (:u)", u=user_id)
    db(
        migrated_database,
        "INSERT INTO resume_versions (user_id, resume_id, version_no, kind, file_key, file_name,"
        " mime_type, file_size) SELECT :u, id, 1, 'master', 'k', 'cv.pdf', 'application/pdf', 1"
        " FROM resumes WHERE user_id = :u",
        u=user_id,
    )
    db(
        migrated_database,
        "UPDATE resumes SET active_version_id ="
        " (SELECT id FROM resume_versions WHERE user_id = :u)",
        u=user_id,
    )
    db(
        migrated_database,
        "INSERT INTO resume_ats_reports (user_id, resume_version_id, ats_score, section_scores,"
        " strengths, missing_skills, top_roles, suggestions, model, prompt_version)"
        " SELECT :u, id, 70, '{}', '[]', '[]', '[\"Mobile Engineer\", \"React Native Developer\"]',"
        " '[]', 'm', 'v' FROM resume_versions WHERE user_id = :u",
        u=user_id,
    )

    body = client.get(f"{API}/suggested-roles", headers=user).json()
    assert body == {
        "roles": ["Mobile Engineer", "React Native Developer"],
        "location": "Hyderabad",
        "hint": None,
    }


# ---------- saved searches ----------


def test_saved_search_crud_and_validation(client: TestClient, migrated_database: str) -> None:
    _, user = make_user(client, migrated_database, "a@example.com")
    body = {"name": "RN Hyderabad", "keywords": "React Native", "location": "Hyderabad"}

    created = client.post(SAVED, json=body, headers=user)
    too_often = client.post(SAVED, json={**body, "schedule_cron": "*/10 * * * *"}, headers=user)
    nonsense = client.post(SAVED, json={**body, "schedule_cron": "every day"}, headers=user)

    assert created.status_code == 201
    saved = created.json()
    assert saved["schedule_cron"] == "0 8 * * *" and saved["is_active"] is True
    assert saved["next_run_at"] is not None
    assert too_often.status_code == nonsense.status_code == 422
    assert too_often.json()["error"]["code"] == "INVALID_SCHEDULE"

    paused = client.patch(f"{SAVED}/{saved['id']}", json={"is_active": False}, headers=user).json()
    assert paused["is_active"] is False and paused["next_run_at"] is None
    renamed = client.patch(
        f"{SAVED}/{saved['id']}", json={"name": "RN", "schedule_cron": "30 9 * * 1-5"}, headers=user
    ).json()
    assert (renamed["name"], renamed["schedule_cron"]) == ("RN", "30 9 * * 1-5")

    assert client.delete(f"{SAVED}/{saved['id']}", headers=user).status_code == 204
    assert client.get(SAVED, headers=user).json() == []


def test_active_saved_searches_are_limited(
    client: TestClient, migrated_database: str, settings: Settings
) -> None:
    _, user = make_user(client, migrated_database, "a@example.com")
    body = {"name": "s", "keywords": "React Native"}
    for _ in range(settings.max_active_saved_searches):
        assert client.post(SAVED, json=body, headers=user).status_code == 201

    over = client.post(SAVED, json=body, headers=user)
    paused = client.post(SAVED, json={**body, "is_active": False}, headers=user)

    assert over.status_code == 429
    assert over.json()["error"]["code"] == "SAVED_SEARCH_LIMIT"
    assert paused.status_code == 201  # paused searches do not count


def test_saved_searches_are_private(client: TestClient, migrated_database: str) -> None:
    _, alice = make_user(client, migrated_database, "alice@example.com")
    _, bob = make_user(client, migrated_database, "bob@example.com")
    saved_id = client.post(SAVED, json={"name": "a", "keywords": "React"}, headers=alice).json()[
        "id"
    ]

    assert client.get(SAVED, headers=bob).json() == []
    assert client.patch(f"{SAVED}/{saved_id}", json={"name": "x"}, headers=bob).status_code == 404
    assert client.post(f"{SAVED}/{saved_id}/run", headers=bob).status_code == 404
    assert client.delete(f"{SAVED}/{saved_id}", headers=bob).status_code == 404


def test_saved_search_run_notifies_only_about_new_jobs(
    app: FastAPI, client: TestClient, migrated_database: str, settings: Settings, tmp_path: Path
) -> None:
    _, user = make_user(client, migrated_database, "a@example.com")
    saved_id = client.post(
        SAVED, json={"name": "RN Hyderabad", "keywords": "React Native"}, headers=user
    ).json()["id"]
    source = FakeJobSource([make_job(1), make_job(2)])

    for _ in range(2):
        started = client.post(f"{SAVED}/{saved_id}/run", headers=user).json()
        assert _work(app, settings, started["task_id"], tmp_path, source) is Outcome.SUCCEEDED

    notes = client.get("/api/v1/notifications", headers=user).json()["items"]
    assert [n["title"] for n in notes] == ["2 new jobs for “RN Hyderabad”"]
    assert notes[0]["link"].startswith("/jobs/searches/")
    runs = client.get(f"{API}/searches", headers=user).json()
    assert [r["saved_search_id"] for r in runs] == [saved_id, saved_id]


def test_new_search_is_answered_from_the_shared_catalog(
    app: FastAPI, client: TestClient, migrated_database: str, settings: Settings, tmp_path: Path
) -> None:
    """Phase 25: jobs someone already fetched answer a similar search without a JSearch call."""
    catalog = settings.model_copy(update={"job_catalog_min_results": 3})
    _, first = make_user(client, migrated_database, "a@example.com")
    _, second = make_user(client, migrated_database, "b@example.com")
    source = FakeJobSource([make_job(n) for n in range(1, 5)])
    _search_and_run(app, client, catalog, tmp_path, first, source, location="Hyderabad")
    assert len(source.queries) == 1

    # Another user, other words for the same role: answered from the catalog.
    run = _search_and_run(
        app,
        client,
        catalog,
        tmp_path,
        second,
        source,
        keywords="react native developer",
        location="hyderabad",
    )
    assert len(source.queries) == 1
    assert run["query"]["from_catalog"] is True
    assert (run["results_count"], run["new_jobs_count"]) == (4, 4)
    assert run["can_load_more"] is True  # Load more asks JSearch
    (hits,) = db(
        migrated_database,
        "SELECT count(*) FROM provider_calls WHERE cached AND query->>'catalog' = 'true'",
    )[0]
    assert hits == 1  # shown to the admin as a free cache hit

    # "Fetch fresh jobs" asks JSearch; so does a search the catalog cannot answer.
    _search_and_run(app, client, catalog, tmp_path, second, source, fresh=True)
    _search_and_run(app, client, catalog, tmp_path, second, source, location="Pune")
    _search_and_run(app, client, catalog, tmp_path, second, source, remote_only=True)
    assert len(source.queries) == 4

    # Job types: the catalog answers only with jobs of the chosen type.
    part_time = {"employment_types": ["PARTTIME", "CONTRACTOR", "PARTTIME"]}
    _search_and_run(app, client, catalog, tmp_path, second, source, **part_time)
    assert len(source.queries) == 5  # the catalog has no part-time jobs yet
    assert source.queries[-1].employment_types == ("CONTRACTOR", "PARTTIME")
    db(migrated_database, "UPDATE jobs SET employment_type = 'Part-time'")
    run = _search_and_run(app, client, catalog, tmp_path, second, source, **part_time)
    assert (len(source.queries), run["query"]["from_catalog"]) == (5, True)


def test_load_more_after_a_catalog_answer_asks_jsearch(
    app: FastAPI, client: TestClient, migrated_database: str, settings: Settings, tmp_path: Path
) -> None:
    catalog = settings.model_copy(update={"job_catalog_min_results": 2})
    _, first = make_user(client, migrated_database, "a@example.com")
    _, second = make_user(client, migrated_database, "b@example.com")
    source = FakeJobSource([make_job(n) for n in range(1, 4)])
    _search_and_run(app, client, catalog, tmp_path, first, source)
    run = _search_and_run(app, client, catalog, tmp_path, second, source)
    assert (len(source.queries), run["pages_loaded"]) == (1, 0)

    more = client.post(f"{API}/searches/{run['id']}/more", headers=second).json()
    fresh = FakeJobSource([make_job(n) for n in range(11, 21)])
    assert _work(app, catalog, more["task_id"], tmp_path, fresh) is Outcome.SUCCEEDED

    run = client.get(f"{API}/searches/{run['id']}", headers=second).json()
    assert [q.page for q in fresh.queries] == [1]
    assert (run["results_count"], run["pages_loaded"]) == (13, 1)


def test_scheduled_search_is_not_answered_with_jobs_the_user_already_has(
    app: FastAPI, client: TestClient, migrated_database: str, settings: Settings, tmp_path: Path
) -> None:
    catalog = settings.model_copy(update={"job_catalog_min_results": 2})
    _, user = make_user(client, migrated_database, "a@example.com")
    saved_id = client.post(
        SAVED, json={"name": "RN", "keywords": "React Native"}, headers=user
    ).json()["id"]
    source = FakeJobSource([make_job(1), make_job(2), make_job(3)])

    for _ in range(2):
        started = client.post(f"{SAVED}/{saved_id}/run", headers=user).json()
        assert _work(app, catalog, started["task_id"], tmp_path, source) is Outcome.SUCCEEDED

    assert len(source.queries) == 2  # its own earlier results did not stop the second call


def test_scheduler_starts_only_due_searches(
    client: TestClient, migrated_database: str, settings: Settings
) -> None:
    user_id, user = make_user(client, migrated_database, "a@example.com")
    pending_id, _ = make_user(client, migrated_database, "p@example.com", approval="pending")
    client.put(
        "/api/v1/users/me/profile",
        json={"links": {}, "timezone": "Asia/Kolkata"},
        headers=user,
    )
    created = datetime(2026, 10, 1, 0, 0, tzinfo=UTC)
    insert = (
        "INSERT INTO saved_searches (user_id, name, keywords, is_active, created_at)"
        " VALUES (:u, :n, 'React Native', :a, :c)"
    )
    db(migrated_database, insert, u=user_id, n="daily", a=True, c=created)
    db(migrated_database, insert, u=user_id, n="paused", a=False, c=created)
    db(migrated_database, insert, u=pending_id, n="pending user", a=True, c=created)

    def tick(now: datetime) -> tuple[int, RecordingDispatcher]:
        async def go() -> tuple[int, RecordingDispatcher]:
            dispatcher = RecordingDispatcher()
            engine = create_engine(settings)
            async with create_session_factory(engine)() as session:
                started = await dispatch_due_searches(session, settings, dispatcher, now)
            await engine.dispose()
            return started, dispatcher

        return asyncio.run(go())

    # 08:00 IST on 2026-10-01 is 02:30 UTC.
    assert tick(datetime(2026, 10, 1, 2, 29, tzinfo=UTC))[0] == 0
    started, dispatcher = tick(datetime(2026, 10, 1, 2, 31, tzinfo=UTC))
    assert started == 1  # only the approved user's active search
    assert [kind for _, kind in dispatcher.sent] == ["job_search"]
    assert tick(datetime(2026, 10, 1, 2, 36, tzinfo=UTC))[0] == 0  # not twice
    assert tick(datetime(2026, 10, 2, 2, 31, tzinfo=UTC))[0] == 1  # next day
    assert db(migrated_database, "SELECT count(*) FROM job_search_runs")[0][0] == 2


def test_recruiter_email_searches_only_for_users_the_admin_allows(
    client: TestClient, migrated_database: str, settings: Settings
) -> None:
    """Phase 19: per-user admin switch; scheduled runs start a LinkedIn contact fetch."""
    _, admin = make_user(client, migrated_database, "admin@example.com", role="admin")
    user_id, user = make_user(client, migrated_database, "a@example.com")
    client.patch("/api/v1/users/me/settings", json={"linkedin_source_enabled": True}, headers=user)
    body = {"name": "RN emails", "keywords": "React Native", "kind": "linkedin"}

    denied = client.post(SAVED, json=body, headers=user)
    assert denied.status_code == 403
    assert denied.json()["error"]["code"] == "LINKEDIN_SCHEDULE_NOT_ALLOWED"
    assert (
        client.patch(
            f"/api/v1/admin/users/{user_id}/permissions",
            json={"linkedin_schedule_allowed": True},
            headers=user,
        ).status_code
        == 403
    )  # users cannot allow themselves

    allow = client.patch(
        f"/api/v1/admin/users/{user_id}/permissions",
        json={"linkedin_schedule_allowed": True},
        headers=admin,
    )
    assert allow.json()["linkedin_schedule_allowed"] is True
    assert client.get("/api/v1/users/me/settings", headers=user).json()["linkedin_schedule_allowed"]
    odd = client.post(SAVED, json={**body, "max_posts": 12}, headers=user)
    assert odd.status_code == 422  # posts per fetch: multiples of 5 only
    saved = client.post(SAVED, json=body, headers=user).json()
    assert (saved["kind"], saved["schedule_cron"], saved["posted_limit"]) == (
        "linkedin",
        "0 9 * * *",
        "24h",
    )
    started = client.post(f"{SAVED}/{saved['id']}/run", headers=user).json()
    assert started["run_id"] is None
    task = client.get(f"/api/v1/tasks/{started['task_id']}", headers=user).json()
    assert task["type"] == "contact_discover"

    def tick(now: datetime) -> list[str]:
        async def go() -> list[str]:
            dispatcher = RecordingDispatcher()
            engine = create_engine(settings)
            async with create_session_factory(engine)() as session:
                await dispatch_due_searches(session, settings, dispatcher, now)
            await engine.dispose()
            return [kind for _, kind in dispatcher.sent]

        return asyncio.run(go())

    db(
        migrated_database,
        "UPDATE saved_searches SET last_run_at = :t",
        t=datetime(2026, 1, 1, tzinfo=UTC),
    )
    assert tick(datetime(2026, 1, 2, 12, tzinfo=UTC)) == ["contact_discover"]

    client.patch(
        f"/api/v1/admin/users/{user_id}/permissions",
        json={"linkedin_schedule_allowed": False},
        headers=admin,
    )
    db(
        migrated_database,
        "UPDATE saved_searches SET last_run_at = :t",
        t=datetime(2026, 1, 1, tzinfo=UTC),
    )
    assert tick(datetime(2026, 1, 2, 12, tzinfo=UTC)) == []  # switched off: stops running
    listed = client.get(SAVED, headers=user).json()[0]
    assert listed["paused_reason"] and listed["next_run_at"] is None
    assert client.post(f"{SAVED}/{saved['id']}/run", headers=user).status_code == 403


def test_a_hidden_company_disappears_everywhere_and_comes_back(
    app: FastAPI, client: TestClient, migrated_database: str, settings: Settings, tmp_path: Path
) -> None:
    from tests.test_analysis import _resume  # imports this module

    user_id, user = make_user(client, migrated_database, "a@example.com")
    _, other = make_user(client, migrated_database, "b@example.com")
    _resume(migrated_database, user_id)
    jobs = [make_job(1, company="Acme "), make_job(2, company="Acme India"), make_job(3)]
    source = FakeJobSource(jobs)
    run = _search_and_run(app, client, settings, tmp_path, user, source)
    _search_and_run(app, client, settings, tmp_path, other, source)

    def hide(*names: str) -> list[str]:
        response = client.patch(
            "/api/v1/users/me/settings", json={"hidden_companies": names}, headers=user
        )
        assert response.status_code == 200, response.text
        return response.json()["hidden_companies"]

    def seen(headers: dict[str, str]) -> tuple[int, ...]:
        summary = client.get(f"{API}/analysis-summary", headers=headers).json()
        return (
            client.get(API, headers=headers).json()["total"],
            client.get(f"{API}/counts", headers=headers).json()["new"],
            summary.get("to_score", -1),
        )

    assert seen(user) == (3, 3, 3)
    assert hide(" ACME ", "acme", "  ") == ["acme"]
    assert seen(user) == (2, 2, 2)  # the whole name counts: "Acme India" stays
    assert seen(other)[:2] == (3, 3)  # only for this user
    shown = client.get(f"{API}/searches/{run['id']}", headers=user).json()["jobs"]
    assert sorted(job["company"].strip() for job in shown) == ["Acme India", "Company 3"]
    assert "Acme ," not in client.get(f"{API}/export.csv", headers=user).text

    # A scheduled search that only finds the hidden company says nothing.
    saved = client.post(SAVED, json={"name": "s", "keywords": "React"}, headers=user).json()["id"]
    started = client.post(f"{SAVED}/{saved}/run", headers=user).json()
    new_job = FakeJobSource([make_job(9, company="ACME")])
    assert _work(app, settings, started["task_id"], tmp_path, new_job) is Outcome.SUCCEEDED
    notes = client.get("/api/v1/notifications", headers=user).json()["items"]
    assert not [n for n in notes if "new job" in n["title"]]

    assert hide() == []
    assert seen(user) == (4, 4, 4)


# ---------- admin change requests: labels, load more, pages, CSV ----------


def test_results_say_which_jobs_are_new(
    app: FastAPI, client: TestClient, migrated_database: str, settings: Settings, tmp_path: Path
) -> None:
    _, user = make_user(client, migrated_database, "a@example.com")
    _search_and_run(
        app, client, settings, tmp_path, user, FakeJobSource([make_job(1), make_job(2)])
    )

    rerun = _search_and_run(
        app, client, settings, tmp_path, user, FakeJobSource([make_job(2), make_job(3)])
    )

    assert [(job["title"][-1], job["is_new"]) for job in rerun["jobs"]] == [
        ("2", False),  # already in the list
        ("3", True),
    ]
    assert (rerun["results_count"], rerun["new_jobs_count"]) == (2, 1)


def test_load_more_appends_the_next_page(
    app: FastAPI, client: TestClient, migrated_database: str, settings: Settings, tmp_path: Path
) -> None:
    _, user = make_user(client, migrated_database, "a@example.com")
    first = _search_and_run(
        app, client, settings, tmp_path, user, FakeJobSource([make_job(n) for n in range(1, 11)])
    )
    assert (first["pages_loaded"], first["can_load_more"]) == (1, True)

    more = client.post(f"{API}/searches/{first['id']}/more", headers=user)
    assert more.status_code == 202
    assert client.get(f"{API}/searches/{first['id']}", headers=user).json()["status"] == "queued"
    page_two = FakeJobSource([make_job(10), make_job(11), make_job(12)])  # 10 repeats
    assert _work(app, settings, more.json()["task_id"], tmp_path, page_two) is Outcome.SUCCEEDED

    run = client.get(f"{API}/searches/{first['id']}", headers=user).json()
    assert (page_two.queries[0].page, page_two.queries[0].num_pages) == (2, 1)
    assert (run["results_count"], run["new_jobs_count"]) == (12, 12)
    assert [job["title"].split()[-1] for job in run["jobs"]][-3:] == ["10", "11", "12"]
    assert (run["pages_loaded"], run["can_load_more"]) == (2, False)  # short page → done
    again = client.post(f"{API}/searches/{first['id']}/more", headers=user)
    assert again.json()["error"]["code"] == "NO_MORE_RESULTS"


def test_load_more_while_running_returns_the_same_task(
    client: TestClient, migrated_database: str
) -> None:
    _, user = make_user(client, migrated_database, "a@example.com")
    started = _search(client, user)

    more = client.post(f"{API}/searches/{started['run_id']}/more", headers=user).json()

    assert more["task_id"] == started["task_id"]


def test_pages_per_search_follow_the_admin_limit(
    app: FastAPI, client: TestClient, migrated_database: str, settings: Settings, tmp_path: Path
) -> None:
    _, user = make_user(client, migrated_database, "a@example.com")
    source = FakeJobSource([make_job(1)])

    # Default: 1 page (10 jobs = one JSearch request) per search.
    over = client.post(f"{API}/search", json={"keywords": "React", "num_pages": 2}, headers=user)
    assert over.status_code == 422 and over.json()["error"]["code"] == "TOO_MANY_PAGES"
    assert "at most 10 jobs" in over.json()["error"]["message"]

    set_platform(migrated_database, jsearch_max_pages=3)
    run = _search_and_run(app, client, settings, tmp_path, user, source, num_pages=3)
    too_many = client.post(
        f"{API}/search", json={"keywords": "React", "num_pages": 4}, headers=user
    )

    assert (source.queries[0].page, source.queries[0].num_pages) == (1, 3)
    assert run["pages_loaded"] == 3
    assert too_many.status_code == 422


def test_load_more_can_be_turned_off_by_the_admin(
    app: FastAPI, client: TestClient, migrated_database: str, settings: Settings, tmp_path: Path
) -> None:
    _, user = make_user(client, migrated_database, "a@example.com")
    first = _search_and_run(
        app, client, settings, tmp_path, user, FakeJobSource([make_job(n) for n in range(1, 11)])
    )
    assert first["can_load_more"] is True

    set_platform(migrated_database, jsearch_allow_load_more=False)

    run = client.get(f"{API}/searches/{first['id']}", headers=user).json()
    more = client.post(f"{API}/searches/{first['id']}/more", headers=user)
    assert run["can_load_more"] is False
    assert more.status_code == 409 and more.json()["error"]["code"] == "LOAD_MORE_DISABLED"


def test_csv_export_follows_filters_and_is_excel_safe(
    app: FastAPI, client: TestClient, migrated_database: str, settings: Settings, tmp_path: Path
) -> None:
    _, user = make_user(client, migrated_database, "a@example.com")
    _, other = make_user(client, migrated_database, "b@example.com")
    jobs = [
        make_job(1, company='=HYPERLINK("http://evil")', salary_min=None),
        make_job(2, title="Développeur React Native ₹"),
    ]
    run = _search_and_run(app, client, settings, tmp_path, user, FakeJobSource(jobs))
    client.patch(
        f"{API}/{run['jobs'][1]['id']}", json={"state": "saved", "notes": "call Ravi"}, headers=user
    )

    everything = client.get(f"{API}/export.csv", headers=user)
    saved = client.get(f"{API}/export.csv?state=saved&include_description=true", headers=user)

    assert everything.status_code == 200
    assert everything.headers["content-type"].startswith("text/csv")
    assert 'filename="jobs-inbox-' in everything.headers["content-disposition"]
    text = everything.content.decode("utf-8")
    assert text.startswith("﻿Title,Company,Location,Remote")
    assert "Match score,Matching skills,Missing skills,Scored" in text.splitlines()[0]
    assert "'=HYPERLINK" in text  # formula neutralised
    assert "Développeur React Native ₹" in text
    assert len(text.strip().splitlines()) == 3  # header + 2 jobs

    saved_lines = saved.content.decode("utf-8").strip().splitlines()
    assert saved_lines[0].endswith("Job description")
    assert len(saved_lines) > 1 and "call Ravi" in saved.content.decode("utf-8")
    assert "Développeur" in saved_lines[1]
    assert "jobs-saved-" in saved.headers["content-disposition"]
    other_lines = (
        client.get(f"{API}/export.csv", headers=other).content.decode().strip().splitlines()
    )
    assert len(other_lines) == 1  # only the header: exports are private
