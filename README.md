# AI Job Offer Tracker

An AI automation in Python that finds job offers, extracts structured data with a large language model (LLM), scores each offer against your skills, and saves the results to a CSV, best matches first.

It works in two ways:

- **Version 1, automation:** reads job offers from a CSV file.
- **Version 2, agent:** an AI agent searches for offers itself through an MCP server (Model Context Protocol), using only read-only tools.

Built with security in mind: API keys never live in the code, every external text is treated as **untrusted data**, and the agent follows the **principle of least privilege**.

## How it works

```
 Version 1                      Version 2
 offers.csv                     Agent (LLM) ──► MCP server: search_jobs, get_job_details
     │                                │
     └──────────────┬─────────────────┘
                    ▼
         Extract (LLM + pydantic) ──► Score ──► results.csv
```

| Step | File | What it does |
| --- | --- | --- |
| Get offers | `src/tracker/io.py` or `src/tracker/agent.py` | Reads a CSV, or lets the agent search through an MCP server |
| Extract | `src/tracker/extract.py` | The LLM returns JSON: title, company, location, salary, remote, skills. `pydantic` validates every field |
| Score | `src/tracker/score.py` | Skill score: compares the offer's skills with yours, from 0 to 100 |
| Score with the LLM | `src/tracker/score_llm.py` | The LLM also weighs your preferences (role priority, city, salary, roles to avoid) and writes a one-line reason. Both scores are saved so you can compare them |
| Save | `src/tracker/io.py` | Writes `output/results.csv`, best matches first |
| LLM provider | `src/tracker/llm.py` | One small interface for OpenAI and Anthropic (Claude). The rest of the code never calls a provider directly |

## Security choices

- **No secrets in the code.** Keys live in a `.env` file listed in `.gitignore`; `.env.example` shows the format.
- **Private preferences.** Your search preferences (roles, minimum salary) live in `data/preferences.md`, which is also in `.gitignore`. Only the empty template `data/preferences.example.md` is public.
- **Least privilege.** The MCP server also offers tools that act on your account, such as sending messages. The agent only sees `search_jobs` and `get_job_details`, and any other tool call is blocked in code, even if the LLM asks for it.
- **Prompt injection.** Job offers and tool results are treated as data: offers are sent inside `<job_offer>` delimiters and the prompts tell the model never to follow instructions inside them. The example data includes an offer with a hidden "ignore all previous instructions" line to test this.
- **Scoring sees only validated fields.** The LLM score receives the fields that `pydantic` already validated, never the raw offer text, so a hidden instruction in an offer does not reach it. If the LLM returns a score outside 0-100, it is rejected and the skill score is used instead.
- **No spreadsheet formula injection.** Text from offers is always written as text in the Excel tracker and in the CSV, so an offer titled `=HYPERLINK(...)` cannot run anything when you open the file. Only `https://` links become clickable.
- **Emails carry only validated fields.** Notifications include the extracted fields and the score's reason, never the raw offer text. SMTP settings live in `.env`, with a Gmail app password instead of your real password.
- **Validated output.** The LLM's answer must match a fixed schema (`pydantic`); anything else is rejected.
- **Supply chain.** The MCP server version is pinned in `.env` instead of using `@latest`, so unreviewed code is never installed automatically.
- **Low volume and minimal logging.** Each run makes at most 4 searches (one page each, offers from the past week) and collects at most 10 offers. Limits are enforced in code, not only in the prompt, and job ids already seen are never opened again. Logs show only job titles and scores.

## Quick start

```bash
git clone https://github.com/<your-user>/job-offer-tracker.git
cd job-offer-tracker
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
cp .env.example .env               # then choose the provider and put its API key in .env
```

**Choose the LLM provider** in `.env`. Only the key of the provider you use is needed:

```bash
LLM_PROVIDER=openai       # default model: gpt-4o-mini
LLM_PROVIDER=anthropic    # default model: claude-haiku-5-5
LLM_MODEL=                # optional, to use another model of that provider
```

**Version 1, from a CSV:**

```bash
job-tracker --offers data/offers_example.csv
```

By default each offer gets an LLM score that uses `data/preferences.md`, with a reason. Use `--scoring skills` to compare skill names only, with no extra LLM call. The CSV keeps both: `score` and `skill_score`.

**Version 2, with the agent:**

```bash
pip install -e ".[agent]"
cp data/preferences.example.md data/preferences.md   # then fill in your preferences
job-tracker --source linkedin --goal "AI and data jobs in Dubai" --max-offers 10
```

Version 2 uses the open-source [LinkedIn MCP server](https://github.com/stickerdaniel/linkedin-mcp-server), which needs [`uv`](https://docs.astral.sh/uv/) and a one-time LinkedIn login.

> **Warning.** That server is not an official LinkedIn API: it controls a browser signed in to your account. LinkedIn's User Agreement prohibits automated access, and accounts can be restricted. Use it at your own risk, keep the volume low, and prefer Version 1 or another data source you are allowed to automate.

## Scheduled runs (every 2 days)

`run_tracker.ps1` runs the agent on your own computer, with your LinkedIn session, and:

- skips offers already seen in earlier runs (`--only-new`, history in `output/seen_offers.json`),
- emails you the 3 best new offers with a score of 60 or more (`--notify`),
- adds the new offers to your application tracker, `output/applications.xlsx` (`--track`),
- writes a log to `output/tracker.log` and emails you an alert if the run fails.

**Application tracker.** Each run only adds new rows at the end, so what you write in the *Estado* column (a drop-down: Nueva, Aplicada, Entrevista, Oferta, Rechazada, Descartada) and in *Notas* is never overwritten. If the file is open in Excel, the new offers wait in a pending file and are added on the next run.

Schedule it with Windows Task Scheduler (every 2 days, "run as soon as possible after a missed start").
It does not run in the cloud (for example GitHub Actions) on purpose: that would mean uploading your LinkedIn session cookies, which give full access to your account.

## Tests

All tests run offline: a fake LLM and a fake MCP server replace the real ones, so no key, account or internet is needed.

```bash
pytest
```

They check, among other things, that write tools are never offered to the agent and are blocked if requested.

## Roadmap

See [ROADMAP.md](ROADMAP.md).
