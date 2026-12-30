import uuid
from collections.abc import Sequence
from dataclasses import dataclass, replace
from datetime import datetime, timedelta
from typing import Any

from sqlalchemy import ColumnElement, Select, case, exists, func, or_, select
from sqlalchemy.dialects.postgresql import distinct_on, insert

from app.domain.jobs import INDIA_CITIES, asked_years, india_city, title_keywords
from app.models.accounts import UserSettings
from app.models.analysis import JobAnalysis
from app.models.enums import (
    ContactSource,
    ContactVerification,
    JobSource,
    JobStatus,
    JobVisibility,
    UserJobState,
)
from app.models.jobs import Job, JobSearchResult, JobSearchRun, SavedSearch, UserJob
from app.models.outreach import Contact
from app.repositories.base import BaseRepository, OwnedRepository

# "Inbox" view: everything the user has not put away.
OPEN_STATES = (UserJobState.NEW, UserJobState.SAVED, UserJobState.ANALYZED)
# The "Hidden" list: skipped jobs and older archived ones (Phase 22 merged the two).
HIDDEN_STATES = (UserJobState.SKIPPED, UserJobState.ARCHIVED)
# `JobFilters.keyword` for jobs no search found. Real keywords have 2+ characters.
NO_SEARCH = "-"
SEARCH_TEXT = func.btrim(JobSearchRun.query["keywords"].astext)
SEARCH_KEY = func.lower(SEARCH_TEXT)


class JobRepository(BaseRepository[Job]):
    """The shared job catalog (not user-owned). Users reach jobs through `user_jobs`."""

    model = Job

    async def by_external_id(self, source: JobSource, external_id: str) -> Job | None:
        result: Job | None = await self.session.scalar(
            select(Job).where(Job.source == source, Job.external_id == external_id)
        )
        return result

    async def catalog_matches(
        self,
        *,
        keywords: str,
        location: str | None,
        country: str | None,
        remote_only: bool,
        posted_since: datetime,
        employment_types: Sequence[str] = (),
        seen_since: datetime,
        limit: int,
        source: JobSource = JobSource.JSEARCH,
    ) -> Sequence[Job]:
        """Phase 25: active public jobs of one source that match a search, best match first.
        `seen_since`: the source returned the job this recently, so it is likely still open.
        Company boards hold every kind of job with long texts, so there the title must match."""
        by_title = source is JobSource.COMPANY_BOARD
        query = func.plainto_tsquery("english", title_keywords(keywords) if by_title else keywords)
        stmt = select(Job).where(
            Job.source == source,
            Job.visibility == JobVisibility.PUBLIC,
            Job.status == JobStatus.ACTIVE,
            Job.search_tsv.bool_op("@@")(query),
            func.coalesce(Job.posted_at, Job.first_seen_at) >= posted_since,
            Job.last_seen_at >= seen_since,
        )
        if by_title:
            stmt = stmt.where(func.to_tsvector("english", Job.title).bool_op("@@")(query))
        if country:
            stmt = stmt.where(func.lower(Job.country) == country.lower())
        if remote_only:
            stmt = stmt.where(Job.is_remote.is_(True))
        if employment_types:
            # Stored as JSearch's label ("Full–time", "Part-time", "Contractor", "Internship").
            stmt = stmt.where(
                or_(*(Job.employment_type.ilike(TYPE_LIKE[t]) for t in employment_types))
            )
        if location:
            names = {location}
            if city := india_city(location):  # "Bangalore" also finds "Bengaluru, Karnataka"
                names |= {city, *INDIA_CITIES[city]}
            patterns = [f"%{_escape_like(name)}%" for name in names]
            stmt = stmt.where(
                or_(
                    *(Job.location.ilike(p, escape="\\") for p in patterns),
                    *(Job.city.ilike(p, escape="\\") for p in patterns),
                )
            )
        rows = await self.session.scalars(
            stmt.order_by(
                func.ts_rank(Job.search_tsv, query).desc(), Job.posted_at.desc().nulls_last()
            ).limit(limit)
        )
        return rows.all()

    async def shared_posts(
        self, *, user_id: uuid.UUID, keywords: str, posted_since: datetime, limit: int
    ) -> Sequence[Job]:
        """Phase 25: LinkedIn hiring posts other users fetched (stored as their private jobs)
        that match a keyword and gave a usable email — newest first, one job per post."""
        query = func.plainto_tsquery("english", keywords)
        has_email = exists().where(
            Contact.job_id == Job.id,
            Contact.user_id == Job.created_by_user_id,
            Contact.source == ContactSource.LINKEDIN_POST,
            Contact.verification != ContactVerification.INVALID,
        )
        first_per_post = (
            select(Job.id)
            .ext(distinct_on(Job.apply_url))
            .where(
                Job.source == JobSource.LINKEDIN_POST,
                Job.created_by_user_id != user_id,
                Job.apply_url.is_not(None),
                Job.search_tsv.bool_op("@@")(query),
                func.coalesce(Job.posted_at, Job.first_seen_at) >= posted_since,
                has_email,
            )
            .order_by(Job.apply_url, Job.first_seen_at)
        )
        rows = await self.session.scalars(
            select(Job)
            .where(Job.id.in_(first_per_post))
            .order_by(func.coalesce(Job.posted_at, Job.first_seen_at).desc())
            .limit(limit)
        )
        return rows.all()

    async def private_post_by_url(self, user_id: uuid.UUID, url: str) -> Job | None:
        result: Job | None = await self.session.scalar(
            select(Job).where(
                Job.source == JobSource.LINKEDIN_POST,
                Job.created_by_user_id == user_id,
                Job.apply_url == url,
            )
        )
        return result

    async def canonical_for(self, dedupe_hash: str, since: datetime) -> Job | None:
        """An active public job with the same company/title/city seen recently."""
        result: Job | None = await self.session.scalar(
            select(Job)
            .where(
                Job.dedupe_hash == dedupe_hash,
                Job.status == JobStatus.ACTIVE,
                Job.visibility == JobVisibility.PUBLIC,
                Job.last_seen_at >= since,
            )
            .order_by(Job.first_seen_at)
            .limit(1)
        )
        return result

    async def insert_new(self, values: dict[str, Any]) -> Job | None:
        """Insert unless (source, external_id) exists (a parallel worker won the race)."""
        years_min, years_max = asked_years(values["title"], values.get("description"))
        job_id = await self.session.scalar(
            insert(Job)
            .values(**values, years_min=years_min, years_max=years_max)
            .on_conflict_do_nothing(index_elements=["source", "external_id"])
            .returning(Job.id)
        )
        return await self.session.get(Job, job_id) if job_id else None

    async def visible(self, job_id: uuid.UUID, user_id: uuid.UUID) -> Job | None:
        """Read rule (Phase 0 §5.3): public jobs, or private jobs the user created."""
        result: Job | None = await self.session.scalar(
            select(Job).where(
                Job.id == job_id,
                or_(Job.visibility == JobVisibility.PUBLIC, Job.created_by_user_id == user_id),
            )
        )
        return result


def company_shown(user_id: uuid.UUID) -> ColumnElement[bool]:
    """False for jobs of a company this user hid. Needed in every query that lists or picks
    a user's jobs.
    shortcut: matches the whole name, so "Acme" does not hide "Acme India"; upgrade if users ask."""
    hidden = select(func.lower(func.unnest(UserSettings.hidden_companies))).where(
        UserSettings.user_id == user_id
    )
    return func.lower(func.btrim(Job.company)).not_in(hidden)


@dataclass(frozen=True)
class JobFilters:
    state: UserJobState | None = None  # None → open states; skipped → skipped + archived
    source: JobSource | None = None
    posted_within_days: int | None = None
    q: str | None = None
    location: str | None = None
    remote_only: bool = False
    sort: str = "posted"  # posted | found | company | score
    min_score: int | None = None
    max_years: int | None = None  # jobs asking for more years are left out; not stated stays
    # Scores count for sorting/filtering only when made with this (the active) resume version.
    active_version_id: uuid.UUID | None = None
    # Phase 9 batch scoring: only jobs without a score for the active resume.
    unscored_only: bool = False
    keyword: str | None = None  # found by a search with these keywords, or NO_SEARCH


class UserJobRepository(OwnedRepository[UserJob]):
    model = UserJob

    async def for_job(self, job_id: uuid.UUID) -> UserJob | None:
        result: UserJob | None = await self.session.scalar(
            self.scoped().where(UserJob.job_id == job_id)
        )
        return result

    async def linked_ids(self, job_ids: Sequence[uuid.UUID]) -> set[uuid.UUID]:
        rows = await self.session.scalars(
            select(UserJob.job_id).where(
                UserJob.user_id == self.owner_id, UserJob.job_id.in_(job_ids)
            )
        )
        return set(rows.all())

    async def link(self, job_id: uuid.UUID) -> bool:
        """Add the job to the user's list. True if it is new for this user."""
        created = await self.session.scalar(
            insert(UserJob)
            .values(user_id=self.owner_id, job_id=job_id)
            .on_conflict_do_nothing(index_elements=["user_id", "job_id"])
            .returning(UserJob.id)
        )
        return created is not None

    def _found_by_search(self, *conditions: ColumnElement[bool]) -> ColumnElement[bool]:
        return exists(
            select(JobSearchResult.job_id)
            .join(JobSearchRun, JobSearchRun.id == JobSearchResult.search_run_id)
            .where(
                JobSearchRun.user_id == self.owner_id,
                JobSearchResult.job_id == Job.id,
                *conditions,
            )
        )

    def _filtered(self, filters: JobFilters) -> Select[UserJob, Job]:
        query = (
            select(UserJob, Job)
            .join(Job, Job.id == UserJob.job_id)
            .outerjoin(
                JobAnalysis,
                (JobAnalysis.job_id == Job.id)
                & (JobAnalysis.user_id == self.owner_id)
                & (JobAnalysis.resume_version_id == filters.active_version_id),
            )
            .where(self._owned(), company_shown(self.owner_id))
        )
        if filters.min_score is not None:
            query = query.where(JobAnalysis.match_score >= filters.min_score)
        if filters.max_years is not None:
            asked = case(
                (UserJob.description_override.is_not(None), UserJob.years_min), else_=Job.years_min
            )
            query = query.where(or_(asked.is_(None), asked <= filters.max_years))
        if filters.unscored_only:
            query = query.where(JobAnalysis.id.is_(None))
        if filters.state is None:
            query = query.where(UserJob.state.in_(OPEN_STATES))
        elif filters.state is UserJobState.SKIPPED:
            query = query.where(UserJob.state.in_(HIDDEN_STATES))
        else:
            query = query.where(UserJob.state == filters.state)
        if filters.source:
            query = query.where(Job.source == filters.source)
        if filters.posted_within_days:
            since = func.now() - timedelta(days=filters.posted_within_days)
            query = query.where(func.coalesce(Job.posted_at, Job.first_seen_at) >= since)
        if filters.q:
            pattern = f"%{_escape_like(filters.q.strip())}%"
            query = query.where(
                or_(Job.title.ilike(pattern, escape="\\"), Job.company.ilike(pattern, escape="\\"))
            )
        if filters.location:
            query = query.where(
                Job.location.ilike(f"%{_escape_like(filters.location.strip())}%", escape="\\")
            )
        if filters.remote_only:
            query = query.where(Job.is_remote.is_(True))
        if filters.keyword == NO_SEARCH:
            query = query.where(~self._found_by_search())
        elif filters.keyword:
            wanted = func.lower(filters.keyword.strip())
            query = query.where(self._found_by_search(wanted == SEARCH_KEY))
        return query

    async def keyword_groups(
        self, filters: JobFilters
    ) -> tuple[Sequence[tuple[str, int]], int, int]:
        """(keywords, jobs) biggest first, then jobs no search found, then all jobs of the view.
        A job found by two searches counts in both groups."""
        view = self._filtered(replace(filters, keyword=None)).subquery()
        jobs = func.count(view.c.job_id.distinct())
        rows = await self.session.execute(
            select(func.max(SEARCH_TEXT), jobs)
            .select_from(view)
            .join(JobSearchResult, JobSearchResult.job_id == view.c.job_id)
            .join(JobSearchRun, JobSearchRun.id == JobSearchResult.search_run_id)
            .where(JobSearchRun.user_id == self.owner_id)
            .group_by(SEARCH_KEY)
            .order_by(jobs.desc(), SEARCH_KEY)
        )
        groups = [(keyword, count) for keyword, count in rows.all()]
        other = self._filtered(replace(filters, keyword=NO_SEARCH)).subquery()
        other_count = await self.session.scalar(select(func.count()).select_from(other)) or 0
        total = await self.session.scalar(select(func.count()).select_from(view)) or 0
        return groups, other_count, total

    async def page(
        self, filters: JobFilters, *, limit: int, offset: int
    ) -> tuple[Sequence[tuple[UserJob, Job]], int]:
        query = self._filtered(filters)
        total = await self.session.scalar(select(func.count()).select_from(query.subquery())) or 0
        order: list[ColumnElement[Any]]
        if filters.sort == "found":
            order = [UserJob.first_found_at.desc()]
        elif filters.sort == "company":
            order = [Job.company.asc(), Job.title.asc()]
        elif filters.sort == "score":
            order = [JobAnalysis.match_score.desc().nulls_last(), Job.posted_at.desc().nulls_last()]
        else:
            order = [Job.posted_at.desc().nulls_last(), UserJob.first_found_at.desc()]
        rows = await self.session.execute(
            query.order_by(*order, Job.id).limit(limit).offset(offset)
        )
        return [(user_job, job) for user_job, job in rows.all()], total

    async def state_counts(self) -> dict[str, int]:
        rows = await self.session.execute(
            select(UserJob.state, func.count())
            .join(Job, Job.id == UserJob.job_id)
            .where(self._owned(), company_shown(self.owner_id))
            .group_by(UserJob.state)
        )
        counts = {state.value: 0 for state in UserJobState}
        for state, count in rows.all():
            counts[UserJobState(state).value] = count
        return counts


TYPE_LIKE = {
    "FULLTIME": "%full%",
    "PARTTIME": "%part%",
    "CONTRACTOR": "%contract%",
    "INTERN": "%intern%",
}


def _escape_like(value: str) -> str:
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


class SavedSearchRepository(OwnedRepository[SavedSearch]):
    model = SavedSearch

    async def all(self) -> Sequence[SavedSearch]:
        rows = await self.session.scalars(self.scoped().order_by(SavedSearch.created_at))
        return rows.all()

    async def active_count(self) -> int:
        query = (
            select(func.count())
            .select_from(SavedSearch)
            .where(self._owned(), SavedSearch.is_active.is_(True))
        )
        return await self.session.scalar(query) or 0


class JobSearchRunRepository(OwnedRepository[JobSearchRun]):
    model = JobSearchRun

    async def recent(self, limit: int) -> Sequence[JobSearchRun]:
        rows = await self.session.scalars(
            self.scoped().order_by(JobSearchRun.created_at.desc()).limit(limit)
        )
        return rows.all()

    async def results(self, run_id: uuid.UUID) -> Sequence[tuple[Job, UserJob | None, bool]]:
        """Jobs of one run (owner-checked by the caller): job, this user's state, is_new."""
        rows = await self.session.execute(
            select(Job, UserJob, JobSearchResult.is_new)
            .join(JobSearchResult, JobSearchResult.job_id == Job.id)
            .outerjoin(UserJob, (UserJob.job_id == Job.id) & (UserJob.user_id == self.owner_id))
            .where(JobSearchResult.search_run_id == run_id, company_shown(self.owner_id))
            .order_by(JobSearchResult.rank)
        )
        return [(job, user_job, is_new) for job, user_job, is_new in rows.all()]

    async def add_result(
        self, run_id: uuid.UUID, job_id: uuid.UUID, rank: int, *, is_new: bool
    ) -> bool:
        """False when the job is already in this run (e.g. repeated on a later page)."""
        added = await self.session.scalar(
            insert(JobSearchResult)
            .values(search_run_id=run_id, job_id=job_id, rank=rank, is_new=is_new)
            .on_conflict_do_nothing()
            .returning(JobSearchResult.job_id)
        )
        return added is not None

    async def result_count(self, run_id: uuid.UUID) -> int:
        query = select(func.count()).where(JobSearchResult.search_run_id == run_id)
        return await self.session.scalar(query) or 0


async def active_saved_searches(session: Any) -> Sequence[SavedSearch]:
    """All active saved searches of all users (for the scheduler; not owner-scoped)."""
    rows = await session.scalars(select(SavedSearch).where(SavedSearch.is_active.is_(True)))
    result: Sequence[SavedSearch] = rows.all()
    return result
