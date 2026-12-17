"""Step 1 and step 4: read offers and skills, save the results."""

import csv
from pathlib import Path

from .models import JobOffer, MatchResult

RESULT_COLUMNS = [
    "title", "company", "location", "salary", "remote",
    "score", "skill_score", "matched_skills", "missing_skills", "reason",
]


def safe_cell(value):
    """Stop spreadsheet formula injection: text starting with = + - @ is shown as text in Excel."""
    if isinstance(value, str) and value[:1] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + value
    return value


def read_offers(path: Path) -> list[str]:
    """Read a CSV with one job offer per row, in a column called 'text'."""
    with path.open(encoding="utf-8") as f:
        return [row["text"].strip() for row in csv.DictReader(f) if row.get("text", "").strip()]


def read_skills(path: Path) -> list[str]:
    """Read one skill per line; lines starting with # are comments."""
    lines = path.read_text(encoding="utf-8").splitlines()
    return [line.strip() for line in lines if line.strip() and not line.startswith("#")]


def read_preferences(path: Path) -> str | None:
    """Read the personal search preferences file, if it exists."""
    if not path.exists():
        return None
    text = path.read_text(encoding="utf-8").strip()
    return text or None


def save_results(rows: list[tuple[JobOffer, MatchResult, MatchResult]], path: Path) -> None:
    """Write the results to a CSV, best matches first.

    Each row is (offer, final match, skill-only match). With --scoring skills
    both matches are the same; with --scoring llm you can compare the two.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    rows = sorted(rows, key=lambda r: r[1].score, reverse=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=RESULT_COLUMNS)
        writer.writeheader()
        for offer, match, skill_match in rows:
            writer.writerow({k: safe_cell(v) for k, v in {
                "title": offer.title,
                "company": offer.company,
                "location": offer.location,
                "salary": offer.salary or "",
                "remote": offer.remote,
                "score": match.score,
                "skill_score": skill_match.score,
                "matched_skills": "; ".join(match.matched_skills),
                "missing_skills": "; ".join(match.missing_skills),
                "reason": match.reason,
            }.items()})
