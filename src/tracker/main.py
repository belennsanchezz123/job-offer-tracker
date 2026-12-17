"""Run the whole pipeline: get offers -> extract -> score -> save."""

import argparse
import logging
from pathlib import Path

from dotenv import load_dotenv

from .extract import extract_offer
from .llm import get_llm
from .io import read_offers, read_preferences, read_skills, save_results
from .score import score_offer

log = logging.getLogger("tracker")


def process(offers: list[str], skills_path: Path, output_path: Path, llm=None) -> int:
    """Extract, score and save a list of raw job offer texts."""
    skills = read_skills(skills_path)
    log.info("Processing %d offers against %d skills", len(offers), len(skills))

    llm = llm or get_llm()  # one provider for all offers
    results = []
    for i, text in enumerate(offers, start=1):
        try:
            offer = extract_offer(text, llm=llm)
        except Exception as exc:  # one bad offer should not stop the rest
            log.warning("Offer %d skipped: %s", i, exc)
            continue
        match = score_offer(offer, skills)
        # Log only the title and score, never the full offer text.
        log.info("Offer %d: %s -> %d/100", i, offer.title, match.score)
        results.append((offer, match))

    save_results(results, output_path)
    log.info("Saved %d results to %s", len(results), output_path)
    return len(results)


def run(offers_path: Path, skills_path: Path, output_path: Path, llm=None) -> int:
    """Version 1: read offers from a CSV file."""
    return process(read_offers(offers_path), skills_path, output_path, llm=llm)


def main() -> None:
    load_dotenv()  # loads the API key from .env (never commit that file)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")

    parser = argparse.ArgumentParser(description="Score job offers against your skills with an LLM.")
    parser.add_argument("--source", choices=["csv", "linkedin"], default="csv",
                        help="csv: read a file. linkedin: let the agent search through the LinkedIn MCP server.")
    parser.add_argument("--offers", type=Path, default=Path("data/offers_example.csv"))
    parser.add_argument("--goal", default="AI and data jobs in Dubai",
                        help="What the agent should search for (linkedin source only).")
    parser.add_argument("--max-offers", type=int, default=10,
                        help="Keep this low: LinkedIn may restrict accounts that automate heavily.")
    parser.add_argument("--preferences", type=Path, default=Path("data/preferences.md"),
                        help="Your private search preferences (not committed). See data/preferences.example.md.")
    parser.add_argument("--skills", type=Path, default=Path("data/my_skills.txt"))
    parser.add_argument("--output", type=Path, default=Path("output/results.csv"))
    args = parser.parse_args()

    llm = get_llm()  # LLM_PROVIDER and LLM_MODEL from .env
    log.info("Using %s (%s)", llm.name, llm.model)

    if args.source == "linkedin":
        from .agent import collect_offers

        preferences = read_preferences(args.preferences)
        if preferences is None:
            log.info("No preferences file at %s; using only --goal", args.preferences)
        offers = collect_offers(args.goal, max_offers=args.max_offers, preferences=preferences, llm=llm)
    else:
        offers = read_offers(args.offers)
    process(offers, args.skills, args.output, llm=llm)


if __name__ == "__main__":
    main()
