"""Phase 27: open jobs from companies' own public job boards (Greenhouse, Lever). No key, no cost.

Only providers whose robots.txt allows reading their API: SmartRecruiters refuses it, so it is
not here. Only jobs in India are kept.
"""

import json
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from datetime import UTC, datetime
from html import unescape
from typing import Any

import httpx

from app.domain.jobs import NormalizedJob, india_city, is_india
from app.integrations.job_page import USER_AGENT, html_to_text
from app.models.enums import JobSource

MAX_BYTES = 20 * 1024 * 1024  # the largest board seen is 5 MB
TIMEOUT_SECONDS = 30.0


class BoardError(Exception):
    """The board could not be read; its stored jobs must stay as they are."""


@dataclass(frozen=True)
class Board:
    provider: str
    slug: str
    company: str

    @property
    def prefix(self) -> str:
        """Start of the external id of every job on this board."""
        return f"{self.provider}:{self.slug}:"


# Owner of each board checked by hand on 2026-12-29. A new company is one line here.
BOARDS = (
    Board("greenhouse", "okta", "Okta"),
    Board("greenhouse", "zscaler", "Zscaler"),
    Board("greenhouse", "mongodb", "MongoDB"),
    Board("greenhouse", "databricks", "Databricks"),
    Board("greenhouse", "rubrik", "Rubrik"),
    Board("greenhouse", "sigmoid", "Sigmoid"),
    Board("greenhouse", "stripe", "Stripe"),
    Board("greenhouse", "twilio", "Twilio"),
    Board("greenhouse", "highradius", "HighRadius"),
    Board("greenhouse", "zenoti", "Zenoti"),
    Board("greenhouse", "inmobi", "InMobi"),
    Board("greenhouse", "druva", "Druva"),
    Board("greenhouse", "commvault", "Commvault"),
    Board("greenhouse", "coinbase", "Coinbase"),
    Board("greenhouse", "glance", "Glance"),
    Board("greenhouse", "cloudsek", "CloudSEK"),
    Board("greenhouse", "groww", "Groww"),
    Board("greenhouse", "elastic", "Elastic"),
    Board("lever", "paytm", "Paytm"),
    Board("lever", "meesho", "Meesho"),
    Board("lever", "zeta", "Zeta"),
    Board("lever", "cred", "CRED"),
    Board("lever", "100ms", "100ms"),
)


async def fetch_board(client: httpx.AsyncClient, board: Board) -> list[NormalizedJob]:
    """The board's open jobs in India. BoardError when it cannot be read or lists no job at
    all (a moved board answers with an empty list; that must not close its jobs)."""
    url, items_of, read = _PROVIDERS[board.provider]
    data = await _get_json(client, url.format(slug=board.slug))
    try:
        items = items_of(data)
        if not items:
            raise BoardError("The board lists no jobs.")
        return [job for item in items if (job := read(board, item))]
    except (KeyError, TypeError, ValueError, AttributeError) as exc:
        raise BoardError("The board answered in an unknown format.") from exc


def board_client() -> httpx.AsyncClient:
    return httpx.AsyncClient(timeout=TIMEOUT_SECONDS, headers={"User-Agent": USER_AGENT})


async def _get_json(client: httpx.AsyncClient, url: str) -> Any:
    body = bytearray()
    try:
        async with client.stream("GET", url) as response:
            if response.status_code != 200:
                raise BoardError(f"The board answered with status {response.status_code}.")
            async for chunk in response.aiter_bytes():
                body += chunk
                if len(body) > MAX_BYTES:
                    raise BoardError("The board is too large.")
    except httpx.HTTPError as exc:
        raise BoardError("The board could not be reached.") from exc
    try:
        return json.loads(body)
    except ValueError as exc:
        raise BoardError("The board did not answer with JSON.") from exc


def _job(
    board: Board,
    item_id: Any,
    *,
    title: str,
    location: str,
    remote: bool,
    description: str,
    url: str,
    posted_at: datetime | None,
    employment_type: str | None = None,
) -> NormalizedJob:
    return NormalizedJob(
        source=JobSource.COMPANY_BOARD,
        external_id=f"{board.prefix}{item_id}",
        title=" ".join(title.split()),
        company=board.company,
        # Boards often name only the city; a search for "India" should find it too.
        location=location if "india" in location.lower() else f"{location}, India".lstrip(", "),
        city=india_city(location),
        country="IN",
        is_remote=remote or "remote" in location.lower(),
        employment_type=employment_type,
        description=description or None,
        apply_url=url,
        posted_at=posted_at,
    )


def _greenhouse(board: Board, item: dict[str, Any]) -> NormalizedJob | None:
    location = ((item.get("location") or {}).get("name") or "").strip()
    if not is_india(location):
        return None
    posted = item.get("first_published") or item.get("updated_at")
    return _job(
        board,
        item["id"],
        title=item["title"],
        location=location,
        remote=False,
        description=html_to_text(unescape(item.get("content") or "")),
        url=item["absolute_url"],
        posted_at=datetime.fromisoformat(posted) if posted else None,
    )


def _lever(board: Board, item: dict[str, Any]) -> NormalizedJob | None:
    categories = item.get("categories") or {}
    places = categories.get("allLocations") or [categories.get("location") or ""]
    location = " / ".join(places)
    country = item.get("country")
    if country not in (None, "", "IN") or not (country == "IN" or is_india(location)):
        return None
    parts = [item.get("descriptionPlain")]
    for section in item.get("lists") or []:
        parts += [section.get("text"), html_to_text(section.get("content") or "")]
    parts.append(item.get("additionalPlain"))
    created = item.get("createdAt")
    return _job(
        board,
        item["id"],
        title=item["text"],
        location=location,
        remote=item.get("workplaceType") == "remote",
        description="\n\n".join(text.strip() for text in parts if text and text.strip()),
        url=item["hostedUrl"],
        posted_at=datetime.fromtimestamp(created / 1000, UTC) if created else None,
        employment_type=categories.get("commitment"),
    )


_Items = Callable[[Any], Iterable[dict[str, Any]]]
_Read = Callable[[Board, dict[str, Any]], NormalizedJob | None]
_PROVIDERS: dict[str, tuple[str, _Items, _Read]] = {
    "greenhouse": (
        "https://boards-api.greenhouse.io/v1/boards/{slug}/jobs?content=true",
        lambda data: data["jobs"],
        _greenhouse,
    ),
    "lever": (
        "https://api.lever.co/v0/postings/{slug}?mode=json",
        lambda data: list(data),
        _lever,
    ),
}
