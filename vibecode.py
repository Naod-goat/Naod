"""Vibecode: beginner-friendly opportunity collector.

This script shows a clean architecture for collecting opportunity postings,
normalizing them, filtering for non-U.S.-citizen friendliness, and saving
results to CSV + SQLite.

Note: It includes mock source data so it runs anywhere.
You can later replace/add real scraping sources (see README.md).
"""

from __future__ import annotations

import csv
import re
import sqlite3
from dataclasses import asdict, dataclass
from datetime import datetime
from typing import Iterable, List, Optional


CSV_OUTPUT = "vibecode_results.csv"
DB_OUTPUT = "vibecode.db"


@dataclass
class Opportunity:
    """Structured opportunity record used throughout the application."""

    title: str
    organization: str
    field: str
    description: str
    requirements_raw: str
    citizenship_info: str
    grade_eligibility: str  # high school / undergraduate / both
    location: str  # remote / in-person / hybrid
    application_deadline: str
    source_url: str


# ----------- Source collection -----------
def fetch_mock_sources() -> List[dict]:
    """Return sample source records.

    Why mock data?
    - Keeps the project runnable without network dependency.
    - Makes filtering logic easy to test.
    - Lets beginners understand the pipeline before adding live scraping.
    """

    return [
        {
            "title": "Remote AI Research Assistant (High School)",
            "organization": "Open Science Lab",
            "field": "CS",
            "description": "Support ML literature review and data labeling for a nonprofit lab.",
            "requirements_raw": "High school students may apply. Python basics preferred.",
            "citizenship_info": "Open to all students. No citizenship required.",
            "grade_eligibility": "high school",
            "location": "remote",
            "application_deadline": "2026-03-10",
            "source_url": "https://example.org/open-science-lab-ai",
        },
        {
            "title": "Summer Biomedical Internship",
            "organization": "Metro Health Institute",
            "field": "Biology",
            "description": "Hands-on biomedical shadowing and lab support.",
            "requirements_raw": "Applicants must be enrolled in undergraduate program.",
            "citizenship_info": "U.S. citizens only.",
            "grade_eligibility": "undergraduate",
            "location": "in-person",
            "application_deadline": "2026-04-15",
            "source_url": "https://example.org/metro-health-summer",
        },
        {
            "title": "Chemistry Outreach Externship",
            "organization": "Community Chemistry Network",
            "field": "Chemistry",
            "description": "Assist with public chemistry demos and basic prep work.",
            "requirements_raw": "High school students may apply; no degree required.",
            "citizenship_info": "International students welcome.",
            "grade_eligibility": "both",
            "location": "hybrid",
            "application_deadline": "Rolling",
            "source_url": "https://example.org/chem-outreach",
        },
        {
            "title": "Engineering Research Trainee",
            "organization": "Future Systems Lab",
            "field": "Engineering",
            "description": "Participate in sensor prototyping and report writing.",
            "requirements_raw": "Bachelor's degree required.",
            "citizenship_info": "Open to all students.",
            "grade_eligibility": "undergraduate",
            "location": "remote",
            "application_deadline": "2026-05-01",
            "source_url": "https://example.org/future-systems-trainee",
        },
    ]



# BeautifulSoup scraping is intentionally omitted from the default runtime
# because this environment blocks dependency installation/network access.
# Add a source-specific scraper later when running locally with bs4+requests installed.


# ----------- Normalization -----------
def normalize_opportunity(raw: dict) -> Opportunity:
    """Normalize raw source fields into the Opportunity dataclass schema."""

    return Opportunity(
        title=clean_text(raw.get("title")),
        organization=clean_text(raw.get("organization")),
        field=clean_text(raw.get("field")),
        description=clean_text(raw.get("description")),
        requirements_raw=clean_text(raw.get("requirements_raw")),
        citizenship_info=clean_text(raw.get("citizenship_info")),
        grade_eligibility=normalize_grade_level(raw.get("grade_eligibility", "")),
        location=normalize_location(raw.get("location", "")),
        application_deadline=clean_text(raw.get("application_deadline")),
        source_url=clean_text(raw.get("source_url")),
    )


def clean_text(value: Optional[str]) -> str:
    """Trim whitespace and collapse repeated spaces."""

    if not value:
        return ""
    return re.sub(r"\s+", " ", value).strip()


def normalize_grade_level(value: str) -> str:
    """Map flexible grade text to: high school / undergraduate / both / unknown."""

    text = clean_text(value).lower()
    if "both" in text:
        return "both"
    if "high school" in text:
        return "high school"
    if "undergraduate" in text or "college" in text:
        return "undergraduate"
    return "unknown"


def normalize_location(value: str) -> str:
    """Map location text to: remote / in-person / hybrid / unknown."""

    text = clean_text(value).lower()
    if "hybrid" in text:
        return "hybrid"
    if "remote" in text or "virtual" in text:
        return "remote"
    if "in-person" in text or "onsite" in text:
        return "in-person"
    return "unknown"


# ----------- Filtering -----------
INCLUDE_CITIZENSHIP_PHRASES = [
    "international students welcome",
    "no citizenship required",
    "open to all students",
]

INCLUDE_HS_PHRASES = ["high school students may apply"]

EXCLUDE_CITIZENSHIP_PHRASES = [
    "u.s. citizens only",
    "us citizens only",
    "must be a u.s. citizen",
]

EXCLUDE_DEGREE_PHRASES = [
    "bachelor's degree required",
    "college degree required",
    "must hold a degree",
]



def is_opportunity_eligible(op: Opportunity) -> bool:
    """Apply project filtering rules and return True if opportunity should be kept."""

    combined_text = " ".join(
        [op.description, op.requirements_raw, op.citizenship_info, op.grade_eligibility]
    ).lower()

    # Rule 1: Exclude explicit U.S.-citizen-only opportunities.
    if any(phrase in combined_text for phrase in EXCLUDE_CITIZENSHIP_PHRASES):
        return False

    # Rule 2: Include if source explicitly says one of the accepted openness phrases.
    has_inclusive_phrase = any(
        phrase in combined_text
        for phrase in (INCLUDE_CITIZENSHIP_PHRASES + INCLUDE_HS_PHRASES)
    )

    # Rule 3: Exclude degree-required roles unless clearly open to high school students.
    requires_degree = any(phrase in combined_text for phrase in EXCLUDE_DEGREE_PHRASES)
    allows_high_school = (
        "high school" in combined_text
        or op.grade_eligibility in {"high school", "both"}
        or any(phrase in combined_text for phrase in INCLUDE_HS_PHRASES)
    )
    if requires_degree and not allows_high_school:
        return False

    # Keep only records with at least one inclusion signal for this project scope.
    return has_inclusive_phrase or allows_high_school


def filter_opportunities(opportunities: Iterable[Opportunity]) -> List[Opportunity]:
    """Filter opportunities and prioritize remote/hybrid research-style roles first."""

    kept = [op for op in opportunities if is_opportunity_eligible(op)]

    def score(op: Opportunity) -> int:
        text = f"{op.title} {op.description} {op.organization}".lower()
        points = 0
        if op.location == "remote":
            points += 3
        elif op.location == "hybrid":
            points += 2

        if any(keyword in text for keyword in ["research", "lab", "nonprofit", "professor"]):
            points += 2
        return points

    return sorted(kept, key=score, reverse=True)


def filter_high_school_eligible(opportunities: Iterable[Opportunity]) -> List[Opportunity]:
    """Return only opportunities that are open to high school students."""

    results: List[Opportunity] = []
    for op in opportunities:
        text = f"{op.requirements_raw} {op.grade_eligibility}".lower()
        if op.grade_eligibility in {"high school", "both"} or "high school" in text:
            results.append(op)
    return results


# ----------- Persistence -----------
def save_to_csv(opportunities: Iterable[Opportunity], filepath: str = CSV_OUTPUT) -> None:
    """Save opportunities to a CSV file."""

    rows = [asdict(op) for op in opportunities]
    fieldnames = [
        "title",
        "organization",
        "field",
        "description",
        "requirements_raw",
        "citizenship_info",
        "grade_eligibility",
        "location",
        "application_deadline",
        "source_url",
    ]

    with open(filepath, "w", newline="", encoding="utf-8") as csv_file:
        writer = csv.DictWriter(csv_file, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def init_db(connection: sqlite3.Connection) -> None:
    """Create database table if it does not already exist."""

    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS opportunities (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            organization TEXT NOT NULL,
            field TEXT,
            description TEXT,
            requirements_raw TEXT,
            citizenship_info TEXT,
            grade_eligibility TEXT,
            location TEXT,
            application_deadline TEXT,
            source_url TEXT NOT NULL,
            pulled_at TEXT NOT NULL,
            UNIQUE(title, source_url)
        );
        """
    )
    connection.commit()


def upsert_opportunities_sqlite(
    opportunities: Iterable[Opportunity], db_path: str = DB_OUTPUT
) -> None:
    """Insert or update opportunities, so weekly reruns refresh existing records."""

    now_iso = datetime.utcnow().isoformat(timespec="seconds") + "Z"
    with sqlite3.connect(db_path) as connection:
        init_db(connection)

        for op in opportunities:
            connection.execute(
                """
                INSERT INTO opportunities (
                    title, organization, field, description, requirements_raw,
                    citizenship_info, grade_eligibility, location,
                    application_deadline, source_url, pulled_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(title, source_url)
                DO UPDATE SET
                    organization = excluded.organization,
                    field = excluded.field,
                    description = excluded.description,
                    requirements_raw = excluded.requirements_raw,
                    citizenship_info = excluded.citizenship_info,
                    grade_eligibility = excluded.grade_eligibility,
                    location = excluded.location,
                    application_deadline = excluded.application_deadline,
                    pulled_at = excluded.pulled_at
                """,
                (
                    op.title,
                    op.organization,
                    op.field,
                    op.description,
                    op.requirements_raw,
                    op.citizenship_info,
                    op.grade_eligibility,
                    op.location,
                    op.application_deadline,
                    op.source_url,
                    now_iso,
                ),
            )
        connection.commit()


# ----------- Reporting -----------
def print_summary(all_ops: List[Opportunity], filtered_ops: List[Opportunity]) -> None:
    """Print a clean terminal summary."""

    hs_only = filter_high_school_eligible(filtered_ops)
    print("\n=== Vibecode Summary ===")
    print(f"Total collected: {len(all_ops)}")
    print(f"After eligibility filtering: {len(filtered_ops)}")
    print(f"High-school-eligible opportunities: {len(hs_only)}")

    print("\nTop opportunities:")
    for idx, op in enumerate(filtered_ops[:10], start=1):
        print(
            f"{idx}. {op.title} | {op.organization} | {op.location} | "
            f"Deadline: {op.application_deadline}"
        )


# ----------- Main pipeline -----------
def run_pipeline() -> List[Opportunity]:
    """Collect, normalize, filter, save, and report opportunities."""

    raw_records = []

    # You can add real scraped sources here later.
    # Example:
    # raw_records.extend(scrape_generic_opportunity_cards("https://public-site.example/opportunities"))

    # For now we always include mock data so the project is runnable.
    raw_records.extend(fetch_mock_sources())

    normalized = [normalize_opportunity(record) for record in raw_records]
    filtered = filter_opportunities(normalized)

    save_to_csv(filtered, CSV_OUTPUT)
    upsert_opportunities_sqlite(filtered, DB_OUTPUT)
    print_summary(normalized, filtered)

    return filtered


if __name__ == "__main__":
    run_pipeline()
