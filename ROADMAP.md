# Roadmap

- [x] **Version 1:** extract and score job offers from a CSV with an LLM.
- [x] **Version 2:** an agent that searches for offers through an MCP server, limited to read-only tools.
- [x] **Two LLM providers:** OpenAI or Anthropic (Claude), chosen in `.env`.
- [ ] **Structured outputs for Claude.** Use Anthropic's JSON-schema output so extraction no longer depends on parsing the text.
- [ ] **Compare providers.** Run the same offers with both providers and compare quality, cost and speed in a table.
- [x] **LLM-based scoring:** the LLM weighs skills and preferences and explains each score; the skill score is kept to compare.
- [ ] **Read the CV.** Read your CV (PDF or text) and use it to fill any preference you leave empty and to improve the score, instead of relying only on `my_skills.txt`. Keep the CV in `.gitignore`.
- [x] **Lower LinkedIn volume:** at most 4 searches per run, one page each, offers from the past week, and job ids already seen are never opened again.
- [ ] **Email alerts as a source.** Read job alerts from your own mailbox, a source you are allowed to automate.
- [ ] **Prompt-injection test set.** Write 10 offers with hidden instructions and check that none of them changes the output. Report the results in a table.
- [x] **Scheduled run:** every 2 days on your own computer (Windows Task Scheduler), only new offers, email with the best ones and an alert on failure.
- [ ] **Cloud run with GitHub Actions**, only for sources that do not need your LinkedIn session (CSV, job alert emails or a jobs API), reading keys from repository secrets.
- [x] **Application tracker:** an Excel file that grows with every run, with a status drop-down you fill in. Kept out of Git.
- [ ] **Follow-up reminders.** Email a reminder for offers marked *Aplicada* with no news after 2 weeks.
