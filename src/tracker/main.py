"""Run the whole pipeline: get offers -> extract -> skip seen -> score -> save -> notify."""

import argparse
import logging
from pathlib import Path

from dotenv import load_dotenv

from .applications import add_to_tracker
from .extract import extract_offer
from .history import add_linkedin_ids, linkedin_ids, load_history, mark_seen, save_history
from .io import read_offers, read_preferences, read_skills, save_results
from .llm import get_llm
from .notify import notify_new_offers, send_email
from .score import score_offer
from .score_llm import score_offer_llm

log = logging.getLogger("tracker")


def process(offers: list[str], skills_path: Path, output_path: Path, llm=None,
            scoring: str = "llm", preferences: str | None = None,
            history_path: Path | None = None) -> list:
    """Extract, score and save a list of raw job offer texts.

    scoring="skills": only compare skill names (free, no extra LLM call).
    scoring="llm":    the LLM also weighs your preferences and explains the score.
    history_path:     if given, offers seen in earlier runs are skipped, so the
                      results only contain NEW offers (used by scheduled runs).
    Returns the saved rows: (offer, match, skill_match).
    """
    skills = read_skills(skills_path)
    llm = llm or get_llm()  # one provider for all offers
    history = load_history(history_path) if history_path else None
    log.info("Processing %d offers against %d skills (scoring: %s)", len(offers), len(skills), scoring)

    results = []
    for i, text in enumerate(offers, start=1):
        try:
            offer = extract_offer(text, llm=llm)
        except Exception as exc:  # one bad offer should not stop the rest
            log.warning("Offer %d skipped: %s", i, exc)
            continue
        if history is not None and not mark_seen(history, offer):
            log.info("Offer %d: %s already seen; skipped", i, offer.title)
            continue  # no scoring call for offers you already know
        skill_match = score_offer(offer, skills)
        match = skill_match
        if scoring == "llm":
            try:
                match = score_offer_llm(offer, skills, preferences, llm=llm)
            except Exception as exc:  # fall back to the skill score, never crash
                log.warning("Offer %d: LLM score failed (%s); using skill score", i, exc)
        # Log only the title and scores, never the full offer text.
        log.info("Offer %d: %s -> %d/100 (skills %d)", i, offer.title, match.score, skill_match.score)
        results.append((offer, match, skill_match))

    save_results(results, output_path)
    if history is not None:
        save_history(history, history_path)  # only after the results are safely saved
    log.info("Saved %d results to %s", len(results), output_path)
    return results


def run(offers_path: Path, skills_path: Path, output_path: Path, llm=None,
        scoring: str = "llm", preferences: str | None = None) -> list:
    """Version 1: read offers from a CSV file."""
    return process(read_offers(offers_path), skills_path, output_path,
                   llm=llm, scoring=scoring, preferences=preferences)


def setup_logging(log_file: Path | None) -> None:
    """Log to the terminal and, for scheduled runs, also to a file."""
    handlers = [logging.StreamHandler()]
    if log_file:
        log_file.parent.mkdir(parents=True, exist_ok=True)
        handlers.append(logging.FileHandler(log_file, encoding="utf-8"))
    logging.basicConfig(level=logging.INFO, handlers=handlers,
                        format="%(asctime)s %(levelname)s %(message)s")


def main() -> None:
    load_dotenv()  # loads the API keys and email settings from .env (never commit that file)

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
    parser.add_argument("--scoring", choices=["llm", "skills"], default="llm",
                        help="llm: score with your preferences and a reason. skills: only compare skill names.")
    parser.add_argument("--skills", type=Path, default=Path("data/my_skills.txt"))
    parser.add_argument("--output", type=Path, default=Path("output/results.csv"))
    # Options for scheduled runs
    parser.add_argument("--only-new", action="store_true",
                        help="Skip offers seen in earlier runs (history in output/seen_offers.json).")
    parser.add_argument("--notify", action="store_true",
                        help="Email the best new offers, and an alert if the run fails (settings in .env).")
    parser.add_argument("--min-score", type=int, default=60, help="Only email offers with this score or more.")
    parser.add_argument("--top", type=int, default=3, help="How many offers to include in the email.")
    parser.add_argument("--track", action="store_true",
                        help="Add the new offers to your Excel tracker (output/applications.xlsx).")
    parser.add_argument("--log-file", type=Path, default=None,
                        help="Also write the log to this file, e.g. output/tracker.log.")
    args = parser.parse_args()

    setup_logging(args.log_file)
    try:
        llm = get_llm()  # LLM_PROVIDER and LLM_MODEL from .env
        log.info("Using %s (%s)", llm.name, llm.model)

        # Preferences guide the agent's search AND the LLM score.
        preferences = read_preferences(args.preferences)
        if preferences is None:
            log.info("No preferences file at %s", args.preferences)

        history_path = Path("output/seen_offers.json") if args.only_new else None
        # LinkedIn ids seen in earlier runs: the agent will not open them again.
        seen_ids = linkedin_ids(load_history(history_path)) if history_path else set()
        before = set(seen_ids)

        if args.source == "linkedin":
            from .agent import collect_offers

            offers = collect_offers(args.goal, max_offers=args.max_offers, preferences=preferences,
                                    llm=llm, seen_ids=seen_ids)
        else:
            offers = read_offers(args.offers)

        rows = process(offers, args.skills, args.output, llm=llm, scoring=args.scoring,
                       preferences=preferences, history_path=history_path)
        if history_path and seen_ids - before:
            # Saved only after the offers were processed, so none is lost if a run fails.
            history = load_history(history_path)
            add_linkedin_ids(history, seen_ids - before)
            save_history(history, history_path)
        if args.track:
            add_to_tracker([(offer, match) for offer, match, _ in rows], Path("output/applications.xlsx"))
        if args.notify:
            notify_new_offers([(offer, match) for offer, match, _ in rows], args.min_score, args.top)
    except Exception as exc:
        # In a scheduled run nobody is watching the terminal: log it and send an alert.
        log.exception("Run failed")
        if args.notify:
            send_email("Job tracker: the run failed",
                       f"The scheduled run failed with this error:\n\n{type(exc).__name__}: {exc}\n\n"
                       "Common causes: the LinkedIn session expired (run: uvx mcp-server-linkedin --login), "
                       "the API key is wrong, or there is no credit left.")
        raise SystemExit(1)


if __name__ == "__main__":
    main()
