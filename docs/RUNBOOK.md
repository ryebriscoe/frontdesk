# Runbook

What to do when something breaks. One short section per failure. It grows each milestone.

**Status:** Nothing is deployed yet. Sections below are the plan for step 1 (`docs/DESIGN.md` section 16). Exact commands and links are TBD in task 1.3 and get tested before 1.14.

Each section answers: **how you notice**, **check**, **fix**, **after** (postmortem if users were affected).

---

## Site is down

- **Notice:** the CloudFront link does not load, or the API error alarm emails Ariya
- **Check:** does the landing page load (web, S3)? Does `/api/health` answer (API, Lambda)? Is the kill switch on (Lambda concurrency 0)? Is Neon awake and within its hours?
- **Fix:** TBD in 1.3
- **After:** postmortem

## API errors or slow answers alarm

- **Notice:** CloudWatch alarm email
- **Check:** CloudWatch logs for the alarm window. Follow one request ID from start to end.
- **Fix:** TBD in 1.3. If a deploy caused it, roll back (next section).

## Deploy failed and rolled back

- **Notice:** the GitHub Actions deploy run is red, and the health check step failed
- **Check:** the run log, then `/api/health` on the live address to confirm the old version is serving
- **Fix:** reproduce locally, fix on a branch, add a test that catches it
- **Manual rollback:** TBD in 1.3

## Kill switch fired ($1 budget)

- **Notice:** budget alert email, and the API answers with throttling errors
- **Check:** the AWS bill and Cost Explorer. What is charging money?
- **Fix:** remove the cost first. Turn the API back on only after that: `aws lambda delete-function-concurrency --function-name frontdesk-api` (and `frontdesk-worker`, from step 2).
- **Then watch the bill.** The budget may not post again in the same month, so the switch may not fire a second time. Not tested.
- **Stop it by hand, any time:** `aws lambda put-function-concurrency --function-name frontdesk-api --reserved-concurrent-executions 0`
- **After:** postmortem, and a `DECISIONS.md` entry if a setup choice changes

## Neon ran out of free hours

- **Notice:** `/api/health` fails with a database error. The Neon console shows the compute is suspended.
- **Check:** Neon usage page. Which branch used the hours (`dev` or `main`)?
- **Fix:** TBD in 1.3. Never reset `main`.

## Daily AI limit reached (from task 1.16)

- **Notice:** samples show "using saved results"
- **Check:** today's AI cost and calls in `runs`
- **Fix:** TBD in 1.16. Expected behavior, not an outage, unless the limit was hit by abuse.

## CRM sync keeps failing (from task 1.22)

- **Notice:** the request page says it could not be added to the customer system
- **Check:** `outbox` rows with status `failed`, and their `last_error`
- **Fix:** TBD in 1.22. The approval is safe either way.

---

## Postmortem format

Short, blameless, in `docs/postmortems/` (TBD, created at the first one): what happened, when, impact, why, how it was fixed, and the test or alarm that now catches it.
