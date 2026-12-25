import uuid
from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field

from app.models.enums import (
    ApplicationStatus,
    ContactApproval,
    ContactSource,
    ContactVerification,
    DncSource,
    EmailStatus,
    EmailType,
    ReplyCategory,
)

# ---------- Gmail ----------


class GmailStatusRead(BaseModel):
    configured: bool
    connected: bool
    status: str | None
    account_email: str | None
    can_send: bool
    can_read: bool
    connected_at: datetime | None


class GmailConnectRead(BaseModel):
    auth_url: str


# ---------- contacts ----------


class ContactJob(BaseModel):
    id: uuid.UUID
    title: str
    company: str


class ContactRead(BaseModel):
    id: uuid.UUID
    email: str
    name: str | None
    role_title: str | None
    company: str | None
    source: ContactSource
    source_url: str | None
    source_excerpt: str | None
    verification: ContactVerification
    verified_at: datetime | None
    approval: ContactApproval
    approved_at: datetime | None
    blocked: bool
    job: ContactJob | None
    created_at: datetime
    last_emailed_at: datetime | None = None  # last email you sent to this address


class ContactCreate(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    name: str | None = Field(default=None, max_length=200)
    role_title: str | None = Field(default=None, max_length=200)
    company: str | None = Field(default=None, max_length=200)
    job_id: uuid.UUID | None = None
    source_url: str | None = Field(default=None, max_length=1000)


class ContactUpdate(BaseModel):
    name: str | None = Field(default=None, max_length=200)
    role_title: str | None = Field(default=None, max_length=200)
    company: str | None = Field(default=None, max_length=200)
    approval: ContactApproval | None = None


class ContactCounts(BaseModel):
    counts: dict[str, int]
    total: int


class DiscoverRequest(BaseModel):
    keyword: str = Field(min_length=2, max_length=100)
    max_posts: int = Field(default=25, ge=5, le=200)  # capped by Settings › Platform
    posted_limit: Literal["24h", "week", "month"] = "week"
    # Phase 25: skip posts other users already fetched and ask LinkedIn (costs Apify posts).
    fresh: bool = False


class DoNotContactCreate(BaseModel):
    email: str | None = Field(default=None, max_length=254)
    domain: str | None = Field(default=None, max_length=253)
    reason: str | None = Field(default=None, max_length=500)


class DoNotContactRead(BaseModel):
    model_config = {"from_attributes": True}

    id: uuid.UUID
    email: str | None
    domain: str | None
    reason: str | None
    source: DncSource
    created_at: datetime


# ---------- emails ----------


class DraftRequest(BaseModel):
    contact_id: uuid.UUID | None = None  # default: the application's contact


class AttachmentRead(BaseModel):
    id: uuid.UUID
    file_name: str
    mime_type: str
    file_size: int
    download_url: str


class EmailContact(BaseModel):
    id: uuid.UUID
    email: str
    name: str | None
    approval: ContactApproval
    verification: ContactVerification
    # Evidence, so the approval queue can approve contact + email in one look.
    source: ContactSource
    source_url: str | None
    source_excerpt: str | None
    role_title: str | None


class EmailApplication(BaseModel):
    id: uuid.UUID
    status: ApplicationStatus
    job_id: uuid.UUID
    job_title: str
    company: str
    match_score: int | None = None


class EmailRead(BaseModel):
    id: uuid.UUID
    email_type: EmailType
    status: EmailStatus
    from_address: str
    to_address: str
    subject: str
    body_text: str
    approved_at: datetime | None
    scheduled_for: datetime | None
    sent_at: datetime | None
    error: str | None
    gmail_thread_id: str | None
    contact: EmailContact | None
    application: EmailApplication
    attachments: list[AttachmentRead]
    warnings: list[str]
    updated_at: datetime


class EmailUpdate(BaseModel):
    subject: str | None = Field(default=None, max_length=200)
    body_text: str | None = Field(default=None, max_length=10_000)
    contact_id: uuid.UUID | None = None


class ApproveBatch(BaseModel):
    email_ids: list[uuid.UUID] = Field(min_length=1, max_length=100)
    approve_contacts: bool = False  # approval queue: approve pending contacts too


# ---------- replies & automation (Phase 13) ----------


class ReplyClassificationRead(BaseModel):
    model_config = {"from_attributes": True}

    id: uuid.UUID
    category: ReplyCategory
    confidence: float
    summary: str
    suggested_action: str | None
    applied_transition: bool
    user_confirmed: bool | None


class ReplyRead(BaseModel):
    id: uuid.UUID
    status: EmailStatus  # received | bounced
    from_address: str
    subject: str
    body_text: str
    received_at: datetime | None
    classification: ReplyClassificationRead | None


class ReplyConfirm(BaseModel):
    accept: bool


class AutomationRun(BaseModel):
    task_id: uuid.UUID
    status: str
    progress: int
    result: dict[str, object] | None
    error: str | None
    created_at: datetime
    finished_at: datetime | None


class AutomationStatus(BaseModel):
    ready: bool  # resume parsed + Gmail connected
    not_ready_reason: str | None
    saved_ready: int  # saved jobs with an approved contact and no application
    below_minimum: int = 0  # … of those, already scored below the user's minimum
    min_score: int = 0
    max_jobs: int
    scheduled: bool  # Phase 20: runs daily by itself
    hour: int  # … at this local hour
    last_run: AutomationRun | None


class PlatformSettings(BaseModel):
    # Cost control (Phase 14): paid calls per user; 0 = unlimited; cache hits never count.
    jsearch_requests_per_month: int
    apify_posts_per_month: int  # Apify bills per post returned
    apify_runs_per_day: int
    apify_max_posts_per_fetch: int
    # Find jobs: most pages (10 jobs = 1 JSearch request) per search; "Load more" allowed.
    jsearch_max_pages: int
    jsearch_allow_load_more: bool
    # AI mock interview (Phase 15)
    interviews_per_month: int
    interview_minutes: int


class PlatformUpdate(BaseModel):
    jsearch_requests_per_month: int | None = Field(default=None, ge=0, le=100_000)
    apify_posts_per_month: int | None = Field(default=None, ge=0, le=1_000_000)
    apify_runs_per_day: int | None = Field(default=None, ge=0, le=1_000)
    apify_max_posts_per_fetch: int | None = Field(default=None, ge=5, le=200)
    jsearch_max_pages: int | None = Field(default=None, ge=1, le=3)
    jsearch_allow_load_more: bool | None = None
    interviews_per_month: int | None = Field(default=None, ge=0, le=1_000)
    interview_minutes: int | None = Field(default=None, ge=2, le=30)


class QuotaRead(BaseModel):
    used: int
    limit: int  # 0 = unlimited
    left: int | None


class UsageRead(BaseModel):
    jsearch_month: QuotaRead  # requests (1 per results page)
    apify_month: QuotaRead  # LinkedIn posts (Apify bills per post)
    apify_today: QuotaRead  # LinkedIn fetches
    resets_at: datetime
    cached_hits_month: int  # searches answered from the shared cache (free)
    ai_spent_month_usd: Decimal
    ai_budget_usd: Decimal
    # Find jobs limits set by the admin.
    max_jobs_per_search: int
    max_posts_per_fetch: int
    interviews_month: QuotaRead  # mock interviews (Phase 15)
    interview_minutes: int
    interviews_available: bool  # the voice service is configured
    load_more_allowed: bool


class ApproveBatchRead(BaseModel):
    approved: list[uuid.UUID]
    errors: dict[str, str]


class OutboxSummaryRead(BaseModel):
    counts: dict[str, int]
    sent_today: int
    daily_cap: int
    interval_seconds: int
    next_slot: datetime | None
    gmail_connected: bool
    gmail_email: str | None
