---
name: verify-task
description: Procedure to prove a GapFinder AI build task is finished. Use at the end of every numbered task (T0, T1, ...).
---
# Verify a task
1. Re-read the task's CHECK in the spec.
2. Run the relevant tests with `pytest -q` (backend) or the frontend build/lint.
3. For API tasks, call the endpoint with `curl` using a real token and show the response.
4. For UI tasks, use the Browser agent: open the page, perform the steps, take a screenshot.
5. Confirm no secrets were committed (`git diff --staged` and check `.env` is ignored).
6. Write the Walkthrough artifact: what changed, commands run, results, known gaps.
7. If any check fails, fix it before reporting. Never mark a task done with a failing check.
