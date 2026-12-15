# Roadmap

Planned improvements, from easiest to hardest.

- [ ] **LLM-based scoring.** The current score only compares skill names. Add a second score where the LLM reads the offer and the CV and returns a `MatchResult` with a short reason. Compare both scores on the example offers.
- [ ] **Google Sheets output.** Save the results to a Google Sheet instead of a CSV, using a service account. Keep the credentials file out of Git.
- [ ] **Daily run.** Run the tracker every day with GitHub Actions, reading the API key from a repository secret.
- [ ] **Prompt-injection test set.** Write 10 offers with hidden instructions and check that none of them changes the output. Report the results in a table.
- [ ] **Read offers from email.** Read new job alerts from a mailbox instead of a CSV.
