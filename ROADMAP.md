# Roadmap

- [x] **Version 1:** extract and score job offers from a CSV with an LLM.
- [x] **Version 2:** an agent that searches for offers through an MCP server, limited to read-only tools.
- [x] **Two LLM providers:** OpenAI or Anthropic (Claude), chosen in `.env`.
- [ ] **Structured outputs for Claude.** Use Anthropic's JSON-schema output so extraction no longer depends on parsing the text.
- [ ] **Compare providers.** Run the same offers with both providers and compare quality, cost and speed in a table.
- [ ] **LLM-based scoring.** The current score only compares skill names. Add a second score where the LLM reads the offer and your skills and returns a `MatchResult` with a short reason. Compare both scores.
- [ ] **Read the CV.** Read your CV (PDF or text) and use it to fill any preference you leave empty and to improve the score, instead of relying only on `my_skills.txt`. Keep the CV in `.gitignore`.
- [ ] **Email alerts as a source.** Read job alerts from your own mailbox, a source you are allowed to automate.
- [ ] **Prompt-injection test set.** Write 10 offers with hidden instructions and check that none of them changes the output. Report the results in a table.
- [ ] **Daily run.** Run the tracker every day with GitHub Actions, reading the API key from a repository secret.
- [ ] **Google Sheets output.** Save the results to a Google Sheet, keeping the credentials file out of Git.
