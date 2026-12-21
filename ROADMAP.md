# FrontDesk Roadmap

Build one checkpoint at a time, with its tasks in order. Claude Code writes the code, then stops and explains. Check a group off when Ariya has seen it work. Plan the next step only after the current one is approved.

## Step 1: First live version

**Goal:** anyone can open a link, see a sample team request become a real schedule and price, and approve it.

**The sample:** Tuesdays and Thursdays, 6 to 8pm, Jan 12 through Mar 25, 2027, full court. 22 sessions, 3 conflicts, $2,772. Tests use these fixed dates. The live demo shifts them by whole weeks from today (task 1.13).

**Not in this step:** AI, document search, real holds, coach page, sign-in. The sample request's details are already filled in, so no AI key is needed yet.

| # | Task | Done when | Needs |
|---|---|---|---|
| 1.1 | Create the repo and project files from the master prompt | All the docs are in and agree with each other. Ariya approved `AGENTS.md`. | |
| 1.2 | Run it locally: Next.js, FastAPI, and Postgres | One command starts all three. The web page shows the API and database are connected. A setting switches the app between the local database and the shared Neon `dev` branch. Ariya can open both in pgAdmin. Tests use only the local one. Exact versions are written in `DESIGN.md`. | 1.1 |
| 1.3 | Put the empty version online | The public CloudFront link shows the same page: web files in a private S3 bucket, API on AWS Lambda at `/api`, database on the Neon `main` branch. The whole AWS setup is Terraform in `infra/`, with its state in S3. The $1 budget alert and kill switch work before the first deploy. Pull requests show a Terraform plan. `/api/health` works, logs carry a request ID, an alarm emails Ariya on errors, and a failed deploy rolls back. No AWS keys are stored. Neon allows three database users. | 1.2 |
| 1.4 | Run checks on every push | Formatting, type checks, and tests run in GitHub Actions. A broken test blocks the merge. | 1.2 |
| 1.5 | Add tables and a sample gym | Tables match `BACKEND-SCHEMA.md`. One gym cannot read another's rows. Deleting a gym clears all of its data. Courts, hours, closures, rates, discounts, and bookings load from one seed command. Running it twice does not create copies. | 1.2 |
| 1.6 | Build the session list | The sample gives 22 sessions. Sessions after March 14 still start at 6pm local time. Bad dates are rejected. | 1.5 |
| 1.7 | Find conflicts | The sample finds exactly 3. A half court booking blocks the full court. Back-to-back bookings do not clash. | 1.6 |
| 1.8 | Suggest swaps | Swaps follow the PRD order, never overlap each other, and say so when none exist | 1.7 |
| 1.9 | Calculate the price | The sample gives $3,080, then $2,772 after 10% off. Changing the rate to $80 gives $3,520, then $3,168. No price appears in the code. | 1.6 |
| 1.10 | Create the quote | One API call returns the schedule, swaps, price steps, and a reply from a fixed template. The quote keeps the rules it used. | 1.8, 1.9 |
| 1.11 | Approve the quote | Approving twice gives the same result. An approved quote cannot go back to draft. | 1.10 |
| 1.12 | Build the two screens | The landing page shows the message and a "Try it" button. The quote page shows conflicts first, then schedule, price, and approve. Every state in `APP-FLOW.md` section 4 works. Looks follow stage 1 of `UI-STYLE.md` (template, no custom polish). Works on a phone and by keyboard. | 1.11 |
| 1.13 | Make the demo safe to share | Each visitor gets their own copy that resets. Request limits are on. Sample dates are created from today's date, and the coach's message shows the same dates. | 1.3, 1.12 |
| 1.14 | Finish step 1 | All of `CHECKLIST.md` passes. Someone who has never seen it approves the quote within 60 seconds. `MENTAL-MODEL.md` is drafted, and Ariya has put it in his own words. `docs/RUNBOOK.md` covers the step 1 failures. | 1.13 |

### Checkpoints

| Checkpoint | Tasks | What gets explained |
|---|---|---|
| **A. Setup** | 1.1 to 1.2 | How the web app, API, and database talk to each other |
| **B. Online** | 1.3 to 1.4 | How Terraform, CloudFront, S3, Lambda, Neon, and the automatic checks fit together, plus logs, alarms, and rollback |
| **C. Core logic** | 1.5 to 1.9 | The tables, then one request followed from dates to price |
| **D. Working app** | 1.10 to 1.12 | What happens from "Try it" to "Approve" |
| **E. Ready to share** | 1.13 to 1.14 | How the demo stays safe, then the whole system in review |

Task 1.1 still pauses once, so Ariya can approve the project files before any code. Checkpoint A needs Ariya's Neon account and `dev` branch. Checkpoint B needs Ariya for the AWS sign-in and the one-time Terraform state bucket.

**Worth the most attention:** checkpoint C. It is the heart of the product.

### Task details

**Status:** proposed December 21, waiting for Ariya's approval. FR and NFR numbers point to `docs/PRD.md`. "RT" is a required test from the master prompt.

**1.1 Repo and project files.** Done December 21.

**1.2 Run it locally.** DESIGN 17, 18. NFR8.
- Files: `docker-compose.yml`, `db/init/` (creates the three users locally), `api/` (`pyproject.toml`, `app/main.py`, `app/settings.py`, `app/db.py`, `app/logging.py`, `app/routes/health.py`, `tests/`), `web/` (Next.js app, `lib/api.ts`, theme file), `README.md` (short), `AGENTS.md` commands
- Also here, so they are tested before anything is online: JSON logs with a request ID, and `/api/health` with its 30 second database cache
- Verify: `docker compose up` starts all three, and the page says the API and database are connected. Changing `DATABASE_URL` to Neon `dev` shows the same page. pgAdmin opens both. Tests refuse a non-local database. RT: `/api/health` fails when the database is down. Logs drop emails and phone numbers.

**1.3 Put the empty version online.** DESIGN 16, 17. NFR8. Master prompt rule 7. In this order:
1. Check current prices: Lambda zip or container (ECR), CloudFront $0 plan (Terraform support, Lambda origin, rate rule, S3 credit), Neon free limits and three users. Stop if anything costs money.
2. Ariya creates the state bucket. Terraform lesson. Apply the $1 budget and kill switch first, from Ariya's computer.
3. Web bucket, CloudFront with the address function, API Lambda with the Lambda Web Adapter, Parameter Store, GitHub OIDC roles
4. Deploy workflow: apply, upload web, health check, roll back on failure. Alarms and the runbook commands.
- Files: `infra/*.tf`, `infra/terraform.tfvars.example`, `infra/kill_switch/`, `.github/workflows/deploy.yml`, `.github/workflows/plan.yml`, `docs/RUNBOOK.md`
- Verify: the CloudFront link shows the page. RT: a deploy with a broken health check rolls back. The kill switch is tested by sending it a test message, then turned back on. An alarm is tested by forcing its state. A pull request shows a plan. No AWS keys in GitHub.

**1.4 Checks on every push.** DESIGN 15, 17.
- Files: `.github/workflows/ci.yml` (Postgres service container, ruff, mypy, pytest, eslint, tsc, prettier, Playwright)
- Verify: a pull request with a failing test is blocked, then the test is fixed. Ariya turns on branch protection for `main`.

**1.5 Tables and the sample gym.** BACKEND-SCHEMA 3, 4, 6. NFR1, NFR4. Rule 3.
- Files: `api/migrations/` (Alembic, hand-written SQL), `api/app/seed.py` (wipe and seed, local and `dev` only), `api/app/template.py` (insert-only load), `api/tests/db/`
- Verify: RT two people take the same time at once, exactly one wins (20 at once). RT a half court booking blocks the full court, and the reverse. RT one venue cannot read or change another's rows. No venue set returns nothing. RT deleting a venue clears all its data. Seeding twice adds no copies. pgAdmin tour of the tables.

**1.6 Session list.** FR5. DESIGN 8.
- Files: `api/app/schedule/sessions.py`, tests
- Verify: 22 sessions. RT sessions after March 14 start at 6pm local. Rejects end before start, past dates, crossing midnight, and over 120 sessions. Random input tests: sessions never overlap.

**1.7 Find conflicts.** FR6, FR7.
- Files: `api/app/schedule/conflicts.py`, tests
- Verify: exactly 3 in the sample. Half court blocks full, and the reverse. Back-to-back does not clash. Closures and opening hours count.

**1.8 Suggest swaps.** FR8. DESIGN 8.
- Files: `api/app/schedule/swaps.py`, tests
- Verify: the PRD order, 30 minute steps, the earlier time wins a tie, swaps never overlap each other or other sessions in the quote, and "No open time that week" when none exist

**1.9 Calculate the price.** FR9, FR10, FR37. DESIGN 8.
- Files: `api/app/pricing/`, tests
- Verify: $3,080, then $2,772. Rate set to $80 in the database gives $3,520, then $3,168. A missing rate goes to the owner. Sessions across two rate periods, rounding, and the largest discount unless stacking is allowed. Random rates from the tests prove no price lives in code.

**1.10 Create the quote.** FR11 (fixed template), FR37, US1. DESIGN 9.
- Files: `api/app/quotes/build.py`, `api/app/quotes/status.py` (the only place status changes), `api/app/quotes/reply_template.txt`, `api/app/routes/requests.py`, tests
- Verify: one call returns schedule, swaps, price steps, and reply. Total matches sessions and snapshot. RT changing a rate changes the next quote, never one already made. Status only moves in allowed directions.

**1.11 Approve the quote.** US2, FR13 (approve only). DESIGN 10.
- Files: `api/app/routes/quotes.py`, `api/app/quotes/approve.py`, tests
- Verify: RT approving twice has one effect, also when both arrive at once. An approved quote cannot go back to draft or have its reply edited. Approving an old version is refused. Another venue's quote returns "not found".

**1.12 The two screens.** APP-FLOW 3, 4. UI-STYLE stage 1. NFR6, NFR7.
- Files: `web/app/page.tsx`, `web/app/requests/[id]/`, `web/components/`, `web/lib/`, Playwright tests
- Verify: Playwright runs "Try it" to "Approved," then each APP-FLOW state with a faked API answer. An automatic accessibility check, keyboard only, and 320 wide.

**1.13 Safe to share.** FR19, FR20. NFR3, NFR8. DESIGN 13, 17.
- Files: `api/app/demo/` (copy with week shift, cookie, cleanup of expired copies), `api/app/rate_limit.py`, `api/app/routes/demo.py`, web demo states, tests
- Verify: each visitor gets their own copy. Too many tries gives the wait message with a time. Shifted samples always give 22 sessions, 3 conflicts, and $2,772 for any "today". The landing message shows the same dates.

**1.14 Finish step 1.** All of `CHECKLIST.md`, a stranger approves within 60 seconds, `MENTAL-MODEL.md` drafted, `docs/RUNBOOK.md` complete, README updated with real results only.

**Changes from the task list above**
- JSON logs, request IDs, and `/api/health` move from 1.3 into 1.2, so they work locally first
- 1.4 runs before 1.3, so the deploy only ever ships code that passed checks
- 1.12 builds the states that do not need a demo copy. The demo states ("Too many tries," "Continue your demo," "Demo expired") are finished in 1.13, where demo copies arrive.
- A short `README.md` arrives in 1.2, because the repo is public

**Required tests not in step 1:** holds, accept, swaps after approval, staff, calendars, trick requests, document search, the change agent, blocked drafts, and accept tokens in logs arrive with the step that builds them.

### Packages for step 1

Exact versions are chosen in 1.2 and written in `DESIGN.md` section 18. Package managers: npm for the web app, uv for Python.

| Where | Package | Why |
|---|---|---|
| Web | `next`, `react`, `react-dom`, `typescript` | Planned stack |
| Web | `tailwindcss` and its PostCSS plugin | Planned stack |
| Web | shadcn/ui components, which bring `radix-ui`, `class-variance-authority`, `clsx`, `tailwind-merge`, `tw-animate-css` | Planned template UI. Copied into the repo, not a runtime library. |
| Web | `lucide-react` | Planned icons |
| Web, dev | `eslint`, `eslint-config-next`, `prettier` | Formatting and lint checks (1.4) |
| Web, dev | `@playwright/test`, `@axe-core/playwright` | Browser test, and the automatic accessibility check (NFR7) |
| API | `fastapi`, `uvicorn` | Planned API. Uvicorn also runs on Lambda behind the Lambda Web Adapter. |
| API | `pydantic-settings` | Reads settings from the environment |
| API | `psycopg[binary]`, `psycopg-pool` | Talks to Postgres in plain SQL, so the SQL is visible |
| API | `alembic` (brings `sqlalchemy`) | Versioned migrations with a way back. SQLAlchemy is used only by Alembic. |
| API | `tzdata` | Time zone data. Windows has none, and the March time change depends on it. |
| API, dev | `pytest`, `hypothesis`, `httpx` | Tests, random input tests (DESIGN 15), and the FastAPI test client |
| API, dev | `ruff`, `mypy` | Formatting, lint, and type checks |
| Infra | Terraform providers `hashicorp/aws`, `hashicorp/archive` | AWS setup, and zipping the kill switch |
| Infra | Lambda Web Adapter (AWS layer) | Runs the same FastAPI app on Lambda |
| CI | Actions: `actions/checkout`, `actions/setup-node`, `astral-sh/setup-uv`, `hashicorp/setup-terraform`, `aws-actions/configure-aws-credentials` | Checks and deploy, pinned to exact commits |
| Docker | `pgvector/pgvector` (Postgres version matching Neon), `python:3.12-slim`, `node` LTS slim | Local database with pgvector and btree_gist, and the app containers |

Not added: an ORM for queries, a logging library (the standard library writes JSON), a web test runner besides Playwright, and boto3 (already inside Lambda).

## Step 2: Any request, any price rule

Not planned yet. Likely pieces: SQS queue and worker, AI provider, reading requests, flagging missing details, writing replies, checking replies, rental types, price and payment setup, a local grading tool in `evals/`, the first 30 test requests graded by Ariya, AI tracing, prompt versions, and the eval gate on pull requests.

## Later steps

3. Policy answers, with files in S3
4. Safe booking
5. The whole season
6. Connected mode, the AI grader checked against human grades, then Ariya's own UI (stage 2 of `UI-STYLE.md`)
7. Real email
8. Payments
9. Coach accounts and phone app
10. Text messages
11. Social messages and connected inbox
12. AI phone calls
