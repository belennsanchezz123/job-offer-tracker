# AI Job Offer Tracker

An AI automation in Python that reads job offers, extracts structured data with a large language model (LLM), scores each offer against your skills, and saves the results to a CSV, best matches first.

Built with security in mind: API keys never live in the code, and job offers are treated as **untrusted data**, so instructions hidden inside an offer (prompt injection) are not followed.

## How it works

```
offers.csv ──► 1. Read ──► 2. Extract (LLM + pydantic) ──► 3. Score ──► 4. Save ──► results.csv
```

| Step | File | What it does |
| --- | --- | --- |
| 1. Read | `src/tracker/io.py` | Reads one offer per row from a CSV and your skills from a text file |
| 2. Extract | `src/tracker/extract.py` | Sends each offer to the LLM and gets back JSON: title, company, location, salary, remote, skills. `pydantic` validates every field |
| 3. Score | `src/tracker/score.py` | Compares the offer's skills with yours and gives a score from 0 to 100 |
| 4. Save | `src/tracker/io.py` | Writes the results to `output/results.csv`, best matches first |

## Security choices

- **No secrets in the code.** The API key is read from a `.env` file, which is listed in `.gitignore`. `.env.example` shows the format without a real key.
- **Prompt injection.** Each offer is sent inside `<job_offer>` delimiters, and the system prompt tells the model to treat it as data only. The example data includes an offer with a hidden "ignore all previous instructions" line to test this.
- **Validated output.** The LLM's answer must match a fixed schema (`pydantic`); anything else is rejected instead of being saved.
- **Minimal logging.** Logs show only the job title and score, never the full offer text.

## Quick start

```bash
git clone https://github.com/<your-user>/job-offer-tracker.git
cd job-offer-tracker
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -e ".[dev]"

cp .env.example .env               # then put your OpenAI API key in .env
job-tracker                         # uses data/offers_example.csv and data/my_skills.txt
```

Use your own files:

```bash
job-tracker --offers data/my_offers.csv --skills data/my_skills.txt --output output/results.csv
```

## Tests

The tests run offline: a fake LLM client replaces the real API, so no key or internet is needed.

```bash
pytest
```

## Roadmap

See [ROADMAP.md](ROADMAP.md).
