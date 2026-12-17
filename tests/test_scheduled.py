"""Scheduled runs: only new offers, an email with the best ones, safe failures."""

import json
from pathlib import Path

from tracker.history import load_history, mark_seen, offer_key
from tracker.main import process
from tracker.models import JobOffer, MatchResult
from tracker.notify import notify_new_offers
from tracker.score_llm import SCORE_PROMPT

DATA = Path(__file__).parent.parent / "data"
OFFER = JobOffer(title="AI Specialist", company="Nova", location="Dubai", skills=["Python"])
SCORE = {"score": 80, "matched_skills": ["python"], "missing_skills": [], "reason": "Good fit."}


class FakeLLM:
    name, model = "fake", "fake"

    def __init__(self):
        self.score_calls = 0

    def complete_json(self, system, user):
        if system == SCORE_PROMPT:
            self.score_calls += 1
            return json.dumps(SCORE)
        return json.dumps(OFFER.model_dump())


class FakeSMTP:
    """Records the email instead of sending it."""
    sent = []

    def __init__(self, host, port, context=None):
        pass

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def login(self, user, password):
        pass

    def send_message(self, msg):
        FakeSMTP.sent.append(msg)


def email_env(monkeypatch):
    for name, value in {"EMAIL_TO": "me@example.com", "SMTP_HOST": "smtp.example.com",
                        "SMTP_USER": "me@example.com", "SMTP_PASSWORD": "app-password"}.items():
        monkeypatch.setenv(name, value)


def test_same_offer_with_different_spacing_has_same_key():
    other = JobOffer(title="  ai specialist ", company="NOVA", location="dubai", skills=[])
    assert offer_key(OFFER) == offer_key(other)


def test_second_run_skips_seen_offers_and_makes_no_score_call(tmp_path):
    history = tmp_path / "seen.json"
    first = process(["offer"], DATA / "my_skills.txt", tmp_path / "a.csv", llm=FakeLLM(), history_path=history)
    llm = FakeLLM()
    second = process(["offer"], DATA / "my_skills.txt", tmp_path / "b.csv", llm=llm, history_path=history)
    assert len(first) == 1 and len(second) == 0
    assert llm.score_calls == 0  # no money spent on offers you already know


def test_broken_history_file_is_treated_as_empty(tmp_path):
    path = tmp_path / "seen.json"
    path.write_text("not json", encoding="utf-8")
    history = load_history(path)
    assert history == {} and mark_seen(history, OFFER)


def test_email_has_best_offers_only_and_no_raw_text(monkeypatch):
    email_env(monkeypatch)
    FakeSMTP.sent = []
    rows = [(OFFER, MatchResult(score=80, reason="Good fit.")),
            (JobOffer(title="Low", company="X", location="Y"), MatchResult(score=20, reason="Wrong city."))]
    assert notify_new_offers(rows, min_score=60, top=3, smtp_factory=FakeSMTP)
    body = FakeSMTP.sent[0].get_content()
    assert "AI Specialist" in body and "Good fit." in body
    assert "Low" not in body


def test_no_email_when_nothing_is_good_enough(monkeypatch):
    email_env(monkeypatch)
    FakeSMTP.sent = []
    rows = [(OFFER, MatchResult(score=30))]
    assert not notify_new_offers(rows, min_score=60, top=3, smtp_factory=FakeSMTP)
    assert FakeSMTP.sent == []


def test_missing_email_settings_do_not_crash(monkeypatch):
    for name in ("EMAIL_TO", "SMTP_HOST", "SMTP_USER", "SMTP_PASSWORD"):
        monkeypatch.delenv(name, raising=False)
    assert not notify_new_offers([(OFFER, MatchResult(score=90))], 60, 3, smtp_factory=FakeSMTP)


def test_linkedin_ids_share_the_history_file(tmp_path):
    from tracker.history import add_linkedin_ids, linkedin_ids, save_history

    path = tmp_path / "seen.json"
    history = {}
    mark_seen(history, OFFER)
    add_linkedin_ids(history, {"4252026496"})
    save_history(history, path)
    assert linkedin_ids(load_history(path)) == {"4252026496"}
