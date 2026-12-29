"""Phase 8 tasks: run a job search, read a job's public page for its description."""

import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

from app.core.errors import AppError, ExternalServiceError
from app.domain.jobs import Experience, JobQuery, asked_years, classify_description
from app.integrations.job_page import PageFetchError, fetch_job_description
from app.models.enums import (
    DescriptionQuality,
    JobSource,
    NotificationSeverity,
    SearchRunStatus,
)
from app.models.jobs import JobSearchRun, SavedSearch
from app.repositories.jobs import JobRepository, JobSearchRunRepository, UserJobRepository
from app.services.job_catalog import StoreResult, link_catalog_results, store_results
from app.services.notifications import notify
from app.services.usage import JSEARCH, Meter, MeteredJobSource
from app.workers.runner import TaskContext, handler


class JobTaskError(AppError):
    status_code = 409
    code = "JOB_TASK_FAILED"


def _owner(ctx: TaskContext) -> uuid.UUID:
    if ctx.user_id is None:
        raise JobTaskError("Job tasks need an owner.")
    return ctx.user_id


JSEARCH_PAGE_SIZE = 10
# How far back "date posted" reaches when a search is answered from the catalog.
POSTED_DAYS = {"today": 1, "3days": 3, "week": 7, "month": 30, "all": 30}


async def _from_catalog(
    ctx: TaskContext, owner: uuid.UUID, run: JobSearchRun, meter: Meter, num_pages: int
) -> StoreResult | None:
    """Phase 25: answer a new search from jobs already in the shared catalog (no API cost).
    None when the catalog has too few fresh matches — then JSearch is called."""
    settings = ctx.services.settings
    q = run.query
    if not settings.job_catalog_min_results or q.get("fresh"):
        return None
    now = datetime.now(UTC)
    jobs = await JobRepository(ctx.session).catalog_matches(
        keywords=q["keywords"],
        location=q.get("location"),
        country=q.get("country") or "in",
        remote_only=bool(q.get("remote_only")),
        employment_types=tuple(q.get("employment_types") or ()),
        posted_since=now - timedelta(days=POSTED_DAYS.get(q.get("date_posted") or "week", 7)),
        seen_since=now - timedelta(hours=settings.job_catalog_seen_hours),
        limit=JSEARCH_PAGE_SIZE * num_pages,
    )
    useful = len(jobs)
    if run.saved_search_id:
        # A schedule wants new jobs: its own earlier results must not keep JSearch away.
        known = await UserJobRepository(ctx.session, owner_id=owner).linked_ids(
            [job.id for job in jobs]
        )
        useful -= len(known)
    if useful < settings.job_catalog_min_results:
        return None
    stored = await link_catalog_results(ctx.session, owner, run.id, jobs)
    await meter.log_catalog_hit(JSEARCH, {k: q.get(k) for k in CATALOG_KEYS}, len(jobs))
    return stored


BOARD_RESULTS = 10  # company board jobs added to one search


async def _add_board_jobs(
    ctx: TaskContext, owner: uuid.UUID, run: JobSearchRun, stored: StoreResult
) -> StoreResult:
    """Phase 27: matching jobs from company boards, after the normal results. Extra only: they
    never count as "enough" for the catalog, so they cannot replace a JSearch request."""
    q = run.query
    now = datetime.now(UTC)
    posted = q.get("date_posted") or "week"
    # "Any time" really means any: a board job is open however old it is.
    days = 36_500 if posted == "all" else POSTED_DAYS.get(posted, 7)
    jobs = await JobRepository(ctx.session).catalog_matches(
        source=JobSource.COMPANY_BOARD,
        keywords=q["keywords"],
        location=q.get("location"),
        country=q.get("country") or "in",
        remote_only=bool(q.get("remote_only")),
        employment_types=tuple(q.get("employment_types") or ()),
        posted_since=now - timedelta(days=days),
        seen_since=now - timedelta(hours=ctx.services.settings.job_catalog_seen_hours),
        limit=BOARD_RESULTS,
    )
    extra = await link_catalog_results(ctx.session, owner, run.id, jobs)
    return StoreResult(
        stored.results + extra.results,
        stored.new_for_user + extra.new_for_user,
        stored.new_in_catalog,
    )


CATALOG_KEYS = ("keywords", "location", "country", "remote_only", "date_posted")


def _query(run: JobSearchRun, page: int, num_pages: int) -> JobQuery:
    q = run.query
    return JobQuery(
        page=page,
        keywords=q["keywords"],
        location=q.get("location"),
        experience=Experience(q["experience"]) if q.get("experience") else None,
        remote_only=bool(q.get("remote_only")),
        employment_types=tuple(q.get("employment_types") or ()),
        country=q.get("country") or "in",
        date_posted=q.get("date_posted") or "week",
        num_pages=num_pages,
    )


@handler("job_search", "Job search", link="/jobs")
async def job_search(ctx: TaskContext) -> dict[str, Any]:
    owner = _owner(ctx)
    run = await JobSearchRunRepository(ctx.session, owner_id=owner).get(
        uuid.UUID(str(ctx.task.payload.get("run_id")))
    )
    if run is None:
        raise JobTaskError("The search no longer exists.")
    run.status = SearchRunStatus.RUNNING
    run.started_at = run.started_at or datetime.now(UTC)
    run.error = None
    await ctx.progress(10)

    settings = ctx.services.settings
    # First run: pages 1..num_pages. "Load more": the payload names the next page.
    page = int(ctx.task.payload.get("page") or 1)
    num_pages = int(ctx.task.payload.get("num_pages") or run.query.get("num_pages") or 1)
    # Shared cache + per-user quota + usage log (Phase 14 cost control).
    meter = Meter(ctx.session, settings, ctx.services.redis, owner)
    source = MeteredJobSource(meter, ctx.services.jobs)
    # A new search tries the catalog first; "Load more" (its payload names a page, which is 1
    # after a catalog answer) always asks JSearch.
    new_search = "page" not in ctx.task.payload
    if new_search:
        catalog = await _from_catalog(ctx, owner, run, meter, num_pages)
        if catalog is not None:
            catalog = await _add_board_jobs(ctx, owner, run, catalog)
            run.query = {**run.query, "from_catalog": True}  # Load more then fetches page 1
            return await _finish(ctx, owner, run, catalog, page=page, num_pages=num_pages)
    try:
        items = await source.search(_query(run, page, num_pages))
    except AppError as exc:
        retrying = (
            isinstance(exc, ExternalServiceError) and ctx.task.attempts <= settings.task_max_retries
        )
        if not retrying:
            run.status = SearchRunStatus.FAILED
            run.error = exc.message
            run.finished_at = datetime.now(UTC)
            await ctx.session.commit()
        raise
    await ctx.progress(60)

    stored = await store_results(
        ctx.session, owner, run.id, items, dedupe_days=settings.job_dedupe_days
    )
    if new_search:
        stored = await _add_board_jobs(ctx, owner, run, stored)
    run.query = {  # new dict so the JSONB change is saved
        **run.query,
        "pages_loaded": page + num_pages - 1,
        # A short page means JSearch has nothing further for this query.
        "exhausted": len(items) < JSEARCH_PAGE_SIZE * num_pages,
    }
    return await _finish(ctx, owner, run, stored, page=page, num_pages=num_pages)


async def _finish(
    ctx: TaskContext,
    owner: uuid.UUID,
    run: JobSearchRun,
    stored: StoreResult,
    *,
    page: int,
    num_pages: int,
) -> dict[str, Any]:
    run.status = SearchRunStatus.SUCCEEDED
    run.results_count += stored.results
    run.new_jobs_count += stored.new_for_user
    run.finished_at = datetime.now(UTC)

    if run.saved_search_id:
        # Scheduled runs only notify when there is something new.
        ctx.notify_on_success = False
        saved = await ctx.session.get(SavedSearch, run.saved_search_id)
        shown = await JobSearchRunRepository(ctx.session, owner_id=owner).results(run.id)
        new = sum(is_new for _, _, is_new in shown)  # without companies the user hid
        if new and saved is not None:
            plural = "s" if new != 1 else ""
            notify(
                ctx.session,
                owner,
                type="saved_search_new_jobs",
                title=f"{new} new job{plural} for “{saved.name}”",
                link=f"/jobs/searches/{run.id}",
                severity=NotificationSeverity.SUCCESS,
            )
    return {
        "run_id": str(run.id),
        "page": page,
        "num_pages": num_pages,
        "results": stored.results,
        "new_jobs": stored.new_for_user,
        "new_in_catalog": stored.new_in_catalog,
    }


@handler("job_fetch_page", "Job description fetch", link="/jobs")
async def job_fetch_page(ctx: TaskContext) -> dict[str, Any]:
    owner = _owner(ctx)
    job = await JobRepository(ctx.session).visible(
        uuid.UUID(str(ctx.task.payload.get("job_id"))), owner
    )
    if job is None or not job.apply_url:
        raise JobTaskError("The job or its apply link no longer exists.")
    await ctx.progress(20)
    try:
        text = await fetch_job_description(job.apply_url, ctx.services.settings)
    except PageFetchError as exc:
        raise JobTaskError(f"{exc.reason} Please paste the job description instead.") from exc

    quality = classify_description(text)
    if quality is DescriptionQuality.MISSING or len(text) <= len(job.description or ""):
        raise JobTaskError(
            "No better job description was found on the page. Please paste it instead."
        )
    job.description = text  # public page text → stored on the shared job for everyone
    job.description_quality = quality
    job.years_min, job.years_max = asked_years(job.title, text)
    return {"job_id": str(job.id), "quality": quality.value, "characters": len(text)}
