"""Remember which offers were already seen, so each run shows only NEW ones.

An offer is identified by its title, company and location (after extraction),
so the same job found again in a later search is not reported twice.
The history lives in output/, which is in .gitignore.
"""

import hashlib
import json
from datetime import date
from pathlib import Path

from .models import JobOffer


def offer_key(offer: JobOffer) -> str:
    """A short fingerprint of the offer; small changes in spacing or case do not matter."""
    text = "|".join(" ".join(v.lower().split()) for v in (offer.title, offer.company, offer.location))
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def load_history(path: Path) -> dict[str, str]:
    """Return {offer key: date first seen}. A missing or broken file means an empty history."""
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return {}


def save_history(history: dict[str, str], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(history, indent=2), encoding="utf-8")


def mark_seen(history: dict[str, str], offer: JobOffer) -> bool:
    """Add the offer to the history. Returns True if it was new."""
    key = offer_key(offer)
    if key in history:
        return False
    history[key] = date.today().isoformat()
    return True


# LinkedIn job ids are stored in the same history, with a prefix.
LINKEDIN_PREFIX = "li:"


def linkedin_ids(history: dict[str, str]) -> set[str]:
    return {k[len(LINKEDIN_PREFIX):] for k in history if k.startswith(LINKEDIN_PREFIX)}


def add_linkedin_ids(history: dict[str, str], ids: set[str]) -> None:
    today = date.today().isoformat()
    for job_id in ids:
        history.setdefault(LINKEDIN_PREFIX + job_id, today)
