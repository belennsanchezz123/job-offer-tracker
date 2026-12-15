"""Run the whole pipeline: read -> extract -> score -> save."""

import argparse
import logging
from pathlib import Path

from dotenv import load_dotenv

from .extract import extract_offer
from .io import read_offers, read_skills, save_results
from .score import score_offer

log = logging.getLogger("tracker")


def run(offers_path: Path, skills_path: Path, output_path: Path, client=None) -> int:
    offers = read_offers(offers_path)
    skills = read_skills(skills_path)
    log.info("Read %d offers and %d skills", len(offers), len(skills))

    results = []
    for i, text in enumerate(offers, start=1):
        try:
            offer = extract_offer(text, client=client)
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


def main() -> None:
    load_dotenv()  # loads OPENAI_API_KEY from .env (never commit that file)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")

    parser = argparse.ArgumentParser(description="Score job offers against your skills with an LLM.")
    parser.add_argument("--offers", type=Path, default=Path("data/offers_example.csv"))
    parser.add_argument("--skills", type=Path, default=Path("data/my_skills.txt"))
    parser.add_argument("--output", type=Path, default=Path("output/results.csv"))
    args = parser.parse_args()

    run(args.offers, args.skills, args.output)


if __name__ == "__main__":
    main()
