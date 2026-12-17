# Scheduled run for Windows Task Scheduler.
# It searches LinkedIn with YOUR session, keeps only new offers,
# and emails you the best ones. Everything stays on your computer.

Set-Location -Path $PSScriptRoot          # the project folder
& "$PSScriptRoot\.venv\Scripts\job-tracker.exe" `
    --source linkedin `
    --goal "AI and data jobs in Dubai" `
    --max-offers 10 `
    --only-new `
    --track `
    --notify `
    --log-file output\tracker.log
exit $LASTEXITCODE
