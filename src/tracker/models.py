"""Data models: the fixed shape every job offer must have after extraction."""

from pydantic import BaseModel, Field


class JobOffer(BaseModel):
    """Structured data the LLM must return for each job offer."""

    title: str = Field(description="Job title, e.g. 'AI Specialist'")
    company: str = Field(description="Company name, or 'Unknown'")
    location: str = Field(description="City and country, or 'Unknown'")
    salary: str | None = Field(default=None, description="Salary as written in the offer, if any")
    remote: bool = Field(default=False, description="True if the offer allows remote work")
    skills: list[str] = Field(default_factory=list, description="Skills or tools the offer asks for")
    url: str | None = Field(default=None, description="Link to the job posting, if the text has one")


class MatchResult(BaseModel):
    """How well an offer fits the candidate."""

    score: int = Field(ge=0, le=100, description="Fit from 0 to 100")
    matched_skills: list[str] = Field(default_factory=list)
    missing_skills: list[str] = Field(default_factory=list)
    reason: str = ""
