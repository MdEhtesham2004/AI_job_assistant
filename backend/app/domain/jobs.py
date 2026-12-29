"""Job rules (Feature doc Modules 02 + 03): query, normalized job, description quality, dedupe."""

import hashlib
import re
from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from enum import StrEnum
from typing import Any, Protocol

from app.models.enums import DescriptionQuality

COMPLETE_MIN_CHARS = 800
PARTIAL_MIN_CHARS = 200
_SECTION_WORDS = re.compile(
    r"responsibilit|requirement|qualification|what you|you will|skills|experience|duties",
    re.IGNORECASE,
)


class Experience(StrEnum):
    """JSearch `job_requirements` values the UI offers."""

    NO_EXPERIENCE = "no_experience"
    UNDER_3_YEARS = "under_3_years_experience"
    MORE_THAN_3_YEARS = "more_than_3_years_experience"
    NO_DEGREE = "no_degree"


@dataclass(frozen=True)
class JobQuery:
    keywords: str
    location: str | None = None
    experience: Experience | None = None
    remote_only: bool = False
    employment_types: tuple[str, ...] = ()  # JSearch values; empty = any type
    country: str = "in"
    date_posted: str = "week"
    page: int = 1  # first JSearch page to fetch
    num_pages: int = 1

    def text(self) -> str:
        """JSearch works best with the location inside the query: "React Native in Hyderabad"."""
        keywords = " ".join(self.keywords.split())
        return f"{keywords} in {self.location.strip()}" if self.location else keywords


@dataclass
class NormalizedJob:
    source: str
    external_id: str
    title: str
    company: str
    company_domain: str | None = None
    location: str | None = None
    city: str | None = None
    country: str | None = None
    is_remote: bool = False
    employment_type: str | None = None
    description: str | None = None
    apply_url: str | None = None
    posted_at: datetime | None = None
    salary_min: Decimal | None = None
    salary_max: Decimal | None = None
    salary_currency: str | None = None
    raw: dict[str, Any] = field(default_factory=dict)

    @property
    def description_quality(self) -> DescriptionQuality:
        return classify_description(self.description)

    @property
    def dedupe_hash(self) -> str:
        return dedupe_hash(self.company, self.title, self.city)


class JobSource(Protocol):
    """A place jobs come from. New sources (Adzuna, RemoteOK …) only implement this."""

    name: str

    async def search(self, query: JobQuery) -> list[NormalizedJob]: ...


def classify_description(text: str | None) -> DescriptionQuality:
    length = len((text or "").strip())
    if length >= COMPLETE_MIN_CHARS and _SECTION_WORDS.search(text or ""):
        return DescriptionQuality.COMPLETE
    if length >= PARTIAL_MIN_CHARS:
        return DescriptionQuality.PARTIAL
    return DescriptionQuality.MISSING


_YEARS = re.compile(
    r"(?<![\d.])(\d{1,2})(?:\.\d)?\s*(?:\+|plus\b)?\s*(?:years?|yrs?)?"  # 3 | 3+ | 2.5 | 3 years
    r"(?:\s*(?:-|–|—|to)\s*(\d{1,2})(?:\.\d)?)?"  # - 5
    r"\s*\+?\s*\)?\s*(?:years?|yrs?)\b(?:\(s\))?",
    re.IGNORECASE,
)
_EXPERIENCE_WORDS = re.compile(r"experience|\bexp\b|expertise|hands-on|working|background", re.I)
# "over the past 5 years", "for over 20 years" (the company's story, not a requirement).
_NOT_ASKED_BEFORE = re.compile(r"\b(past|last|next|first|every|for over|for more than)\s*$", re.I)
# "18 years of age", "15 years full time education", "5 years ago".
_NOT_ASKED_AFTER = re.compile(r"\s*(of\s+)?(age\b|old\b|ago\b|(full[\s-]?time\s+)?education)", re.I)
MAX_ASKED_YEARS = 20  # more than this is a company's age, not a requirement


def asked_years(title: str, description: str | None) -> tuple[int | None, int | None]:
    """Years of experience a job asks for, as (min, max); (None, None) when it does not say.

    The title wins ("Java Developer (3-5 yrs)"). A description often names several numbers
    ("8+ years, with 3+ in a lead role"): the highest minimum is the overall requirement.
    """
    in_title = _mentions(title, needs_context=False)
    found = in_title or _mentions(description or "", needs_context=True)
    return max(found, key=lambda years: years[0]) if found else (None, None)


def _mentions(text: str, *, needs_context: bool) -> list[tuple[int, int | None]]:
    found: list[tuple[int, int | None]] = []
    for match in _YEARS.finditer(text):
        before = text[max(0, match.start() - 60) : match.start()]
        after = text[match.end() : match.end() + 80]
        if _NOT_ASKED_BEFORE.search(before) or _NOT_ASKED_AFTER.match(after):
            continue
        # "8+ years in ML" and "3-5 years" speak for themselves; a bare "2 years" does not.
        clear = match[2] or "+" in match[0] or "plus" in match[0].lower()
        if needs_context and not clear and not _EXPERIENCE_WORDS.search(f"{before} {after}"):
            continue
        low = int(match[1])
        high = int(match[2]) if match[2] else None
        if low <= MAX_ASKED_YEARS:
            found.append((low, high if high and high >= low else None))
    return found


# City → other spellings. Boards and people use both ("Bangalore" / "Bengaluru").
INDIA_CITIES: dict[str, tuple[str, ...]] = {
    "Bengaluru": ("Bangalore",),
    "Gurugram": ("Gurgaon",),
    "Mumbai": ("Bombay",),
    "Chennai": ("Madras",),
    "Kolkata": ("Calcutta",),
    "Kochi": ("Cochin",),
    "Thiruvananthapuram": ("Trivandrum",),
    "Vadodara": ("Baroda",),
    "Visakhapatnam": ("Vizag",),
    "Mysuru": ("Mysore",),
    "Mangaluru": ("Mangalore",),
    "Delhi": (),
    "Hyderabad": (),
    "Pune": (),
    "Noida": (),
    "Ahmedabad": (),
    "Jaipur": (),
    "Chandigarh": (),
    "Coimbatore": (),
    "Indore": (),
    "Lucknow": (),
    "Surat": (),
    "Nagpur": (),
    "Bhubaneswar": (),
}
_CITY_OF = {name.lower(): city for city, other in INDIA_CITIES.items() for name in (city, *other)}
_CITY = re.compile(rf"\b({'|'.join(_CITY_OF)})\b", re.IGNORECASE)


def india_city(location: str | None) -> str | None:
    """The first Indian city named in a location, in one spelling ("Bangalore" → "Bengaluru")."""
    match = _CITY.search(location or "")
    return _CITY_OF[match[1].lower()] if match else None


_ROLE_WORDS = {"engineer", "engineers", "developer", "developers", "programmer", "dev"}


def title_keywords(keywords: str) -> str:
    """The words of a search a job title must contain. Developer and engineer mean the same
    in a title, so they are left out ("react developer" → "react") unless nothing else is left."""
    words = [w for w in keywords.split() if w.lower() not in _ROLE_WORDS]
    return " ".join(words) or keywords


def is_india(location: str | None) -> bool:
    return bool(re.search(r"\bindia\b", location or "", re.IGNORECASE) or india_city(location))


def _norm(value: str | None) -> str:
    return " ".join((value or "").lower().split())


def dedupe_hash(company: str, title: str, city: str | None) -> str:
    """sha256(lower(company) | lower(title) | lower(city)) — Phase 0 §5.3."""
    key = f"{_norm(company)}|{_norm(title)}|{_norm(city)}"
    return hashlib.sha256(key.encode()).hexdigest()
