"""Step 3: score how well an offer fits your skills.

This is a simple baseline that compares skills by name.
score_llm.py adds an LLM score that also uses your preferences and explains why.
"""

from .models import JobOffer, MatchResult

# Different ways of writing the same skill count as one.
ALIASES = {
    "ml": "machine learning",
    "nlp": "natural language processing",
    "llm": "llms",
    "large language models": "llms",
    "genai": "generative ai",
    "py": "python",
}


def normalise(skill: str) -> str:
    s = skill.strip().lower()
    return ALIASES.get(s, s)


def score_offer(offer: JobOffer, my_skills: list[str]) -> MatchResult:
    """Percentage of the offer's skills that you have."""
    mine = {normalise(s) for s in my_skills}
    wanted = {normalise(s) for s in offer.skills}
    if not wanted:
        return MatchResult(score=0, reason="The offer lists no skills.")

    matched = sorted(wanted & mine)
    missing = sorted(wanted - mine)
    score = round(100 * len(matched) / len(wanted))
    return MatchResult(
        score=score,
        matched_skills=matched,
        missing_skills=missing,
        reason=f"{len(matched)} of {len(wanted)} required skills match.",
    )
