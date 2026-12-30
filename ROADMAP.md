# FrontDesk Roadmap

Build one checkpoint at a time, with its tasks in order. Claude Code writes the code, then stops and explains. Check a group off when Ariya has seen it work. Plan the next step only after the current one is approved.

**Where things stand (December 30, 2026):** 1.1, 1.2, and 1.4 are built. Next is merging checkpoints A and B, then checkpoint C. `HANDOVER.md` has the live status. Step 1 grew on December 30 (`DECISIONS.md`): it now includes the AI, a messy data import, and a Numbers page. Terraform moved to step 2.

## Step 1: First release

**Goal:** a live demo that shows the whole idea. A messy request goes in, AI reads it, code checks the dates and price, an agent drafts a sourced reply, the owner approves, and tests prove how well it works.

**The sample:** Tuesdays and Thursdays, 6 to 8pm, Jan 12 through Mar 25, 2027, full court. 22 sessions, 3 conflicts, $2,772. Tests use these fixed dates. The live demo shifts them by whole weeks from today (task 1.13).

**Not in this step:** Terraform, the queue and worker, setup screens, policy uploads, reranking, holds, real booking, the coach page, date swaps by coaches, sign-in, calendar sync, a second venue, and steps 7 to 12. They are all still planned.

**Size:** a tight 3 to 4 weeks part-time. **If it runs late, cut 1.22 (CRM sync) first.** Next, shrink 1.21 to plain tables. Do not cut the evals, tracing, or approval.

Task numbers are labels, not the order. Follow the checkpoints below. New work is numbered from 1.15 so older references stay right.

| # | Task | Done when | Needs |
|---|---|---|---|
| 1.1 | Create the repo and project files from the master prompt | All the docs are in and agree with each other. Ariya approved `AGENTS.md`. | |
| 1.2 | Run it locally: Next.js, FastAPI, and Postgres | One command starts all three. The web page shows the API and database are connected. A setting switches the app between the local database and the shared Neon `dev` branch. Ariya can open both in pgAdmin. Tests use only the local one. Exact versions are written in `DESIGN.md`. | 1.1 |
| 1.3 | Put the app online | The public CloudFront link shows the page: web files in a private S3 bucket, API on AWS Lambda at `/api`, database on the Neon `main` branch. The AWS setup is done by hand once, with every step written in `docs/AWS-SETUP.md`. The $1 budget alert and kill switch work before the first deploy. `/api/health` works, logs carry a request ID, an alarm emails Ariya on errors, and a failed deploy rolls back. No AWS keys are stored. Neon allows three database users. Only `/api/health` answers until 1.13 is done. | 1.4 |
| 1.4 | Run checks on every push | Formatting, type checks, and tests run in GitHub Actions. A broken test blocks the merge. | 1.2 |
| 1.5 | Add tables and a sample gym | Tables match `BACKEND-SCHEMA.md` (all of step 1 except the three policy tables, which come in 1.17). One gym cannot read another's rows. Deleting a gym clears all of its data. Courts, hours, closures, rates, discounts, bookings, customers, and past requests load from one seed command. Running it twice does not create copies. | 1.2 |
| 1.6 | Build the session list | The sample gives 22 sessions. Sessions after March 14 still start at 6pm local time. Bad dates are rejected. | 1.5 |
| 1.7 | Find conflicts | The sample finds exactly 3. A half court booking blocks the full court. Back-to-back bookings do not clash. | 1.6 |
| 1.8 | Suggest swaps | Swaps follow the PRD order, never overlap each other, and say so when none exist | 1.7 |
| 1.9 | Calculate the price | The sample gives $3,080, then $2,772 after 10% off. Changing the rate to $80 gives $3,520, then $3,168. No price appears in the code. | 1.6 |
| 1.10 | Create the quote | One API call returns the schedule, swaps, price steps, and a reply from a fixed template. The template stays as the backup when the AI is down. The quote keeps the rules it used. | 1.8, 1.9 |
| 1.11 | Approve, edit, or reject | Approving twice gives the same result. An approved quote cannot go back to draft. An edited reply is checked again. The first draft is kept beside the edit. Rejecting needs a reason. | 1.10 |
| 1.12 | Build the landing and request screens | The landing page shows the message and a "Try it" button. The request page shows conflicts first, then schedule, price, reply with sources, and approve, edit, or reject. Every state in `APP-FLOW.md` section 4 works. Looks follow stage 1 of `UI-STYLE.md` (template, no custom polish). Works on a phone and by keyboard. | 1.11 |
| 1.13 | Make the demo safe to share | Each visitor gets their own copy that resets. Request limits and the daily AI limit are on. Only then does the live API open past `/api/health`. Sample dates are created from today's date, and the coach's message shows the same dates. | 1.3, 1.12, 1.20, 1.21 |
| 1.14 | Finish step 1 | All of `CHECKLIST.md` passes. Someone who has never seen it approves the quote within 60 seconds. The README has the problem, a diagram, screenshots, real eval results, and limits. A 3 minute demo video exists. `MENTAL-MODEL.md` is drafted, and Ariya has put it in his own words. `docs/RUNBOOK.md` covers the step 1 failures. | All |
| 1.15 | Import messy data | A CSV of old customers or bookings loads. Good rows are added, bad and duplicate rows go to a review list with the row number and a plain reason. Loading the same file twice adds nothing. | 1.5 |
| 1.16 | Read any request | AI turns a message into fixed fields, each marked stated, assumed, or missing. Code validates them. Missing details go to the owner, who can fix a field and rebuild. AI down or limit reached falls back as `DESIGN.md` section 14 says. | 1.10 |
| 1.17 | Search the policies | About 10 made-up policy documents are split, embedded, and searchable by meaning and by keyword. Results are only from this gym and in effect today. Search scores are recorded for meaning only and for combined. | 1.5 |
| 1.18 | Build the reply agent, with tracing | The agent uses read-only tools to answer the coach's questions and draft the reply. Every rule has an exact quote. It stops at its limits. Every step is saved with its input, result, time, tokens, and cost. | 1.16, 1.17 |
| 1.19 | Evals and the gate | 35 cases with answers Ariya approved. One command gives a score per part and lists the failures by group. A pull request that drops a score past the limit is blocked. | 1.18 |
| 1.20 | Inbox, new request, import, and "How it works" screens | A visitor can write their own request, find it in the inbox, open it, and see each AI step. The import screen loads the messy sample file. | 1.12, 1.15, 1.18 |
| 1.21 | Numbers page | Every number comes from a SQL view, and a test checks each one against a hand-counted sample. The page says the gym data is made up. | 1.5, 1.18 |
| 1.22 | CRM sync | An approved quote is sent to a fake CRM exactly once. A failed send retries up to 3 times, then waits for "Try again." | 1.11 |

### Checkpoints

| Checkpoint | Tasks, in this order | What gets explained |
|---|---|---|
| **A. Setup** (built) | 1.1, 1.2 | How the web app, API, and database talk to each other |
| **B. Checks** (built) | 1.4 | How the automatic checks block a bad merge |
| **C. Data and core logic** | 1.5, 1.15, 1.6, 1.7, 1.8, 1.9 | The tables, how a bad row is caught, then one request followed from dates to price |
| **D. AI** | 1.10, 1.11, 1.16, 1.17, 1.18, 1.19 | One message followed through reading, search, the agent, the checks, and the scores |
| **E. Live** | 1.12, 1.20, 1.21, 1.3, 1.13 | What each screen reads, how AWS fits together, and how the demo stays safe |
| **F. Finish** | 1.22, 1.14 | How a sync happens exactly once, then the whole system in review |

Checkpoint D needs Ariya to pick the AI provider and approve the test answers. Checkpoint E needs Ariya for the AWS sign-in.

**Worth the most attention:** checkpoints C and D. C is the heart of the product, and D is the heart of the AI.

### Task details

**Status:** first approved by Ariya on December 21, 2026. Expanded December 30. FR and NFR numbers point to `docs/PRD.md`. "RT" is a required test from the master prompt.

**1.1 Repo and project files.** Done December 21.

**1.2 Run it locally.** DESIGN 17, 18. NFR8.
- Files: `docker-compose.yml`, `db/init/` (creates the three users locally), `api/` (`pyproject.toml`, `app/main.py`, `app/settings.py`, `app/db.py`, `app/logging.py`, `app/routes/health.py`, `tests/`), `web/` (Next.js app, `lib/api.ts`, theme file), `README.md` (short), `AGENTS.md` commands
- Also here, so they are tested before anything is online: JSON logs with a request ID, and `/api/health` with its 30 second database cache
- Verify: `docker compose up` starts all three, and the page says the API and database are connected. Changing `DATABASE_URL` to Neon `dev` shows the same page. pgAdmin opens both. Tests refuse a non-local database. RT: `/api/health` fails when the database is down. Logs drop emails and phone numbers.

**1.3 Put the app online.** DESIGN 16, 17. NFR8. Master prompt rule 7. In this order:
1. Check current prices: Lambda zip or container (ECR), CloudFront $0 plan (Lambda origin, rate rule, how long it waits for an answer), Neon free limits and three users. Stop if anything costs money.
2. Set up the $1 budget and kill switch first
3. Web bucket, CloudFront with the address function, API Lambda with the Lambda Web Adapter, Parameter Store, GitHub OIDC role
4. Deploy workflow: publish a Lambda version, upload web, health check, roll back on failure. Alarms and the runbook commands.
- By hand means AWS CLI commands that Ariya runs or approves, one at a time. Each one is saved in `docs/AWS-SETUP.md` with its name, region, and settings, so 2.1 can bring it into Terraform. No account ID or secret in that file.
- `PUBLIC_DEMO` is off, so every route except `/api/health` says "not found" until 1.13
- Files: `docs/AWS-SETUP.md`, `infra/kill_switch/`, `.github/workflows/deploy.yml`, `docs/RUNBOOK.md`
- Verify: the CloudFront link shows the page. RT: a deploy with a broken health check rolls back. The kill switch is tested by sending it a test message, then turned back on. An alarm is tested by forcing its state. No AWS keys in GitHub.

**1.4 Checks on every push.** DESIGN 15, 17.
- Files: `.github/workflows/ci.yml` (Postgres service container, ruff, mypy, pytest, eslint, tsc, prettier, Playwright)
- Verify: a pull request with a failing test is blocked, then the test is fixed. Ariya turns on branch protection for `main`.

**1.5 Tables and the sample gym.** BACKEND-SCHEMA 3, 4, 6. NFR1, NFR4. Rule 3.
- Files: `api/migrations/` (Alembic, hand-written SQL), `api/app/seed.py` (wipe and seed, local and `dev` only), `api/app/template.py` (insert-only load), `api/tests/db/`
- Verify: RT two people take the same time at once, exactly one wins (20 at once). RT a half court booking blocks the full court, and the reverse. RT one venue cannot read or change another's rows. No venue set returns nothing. RT deleting a venue clears all its data. Seeding twice adds no copies. The seed holds made-up customers and about 40 past requests for the Numbers page, but no AI runs. The one recorded run for the sample request is added in 1.18. pgAdmin tour of the tables.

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

**1.11 Approve, edit, or reject.** US2, FR13, FR24. DESIGN 7, 10.
- Files: `api/app/routes/quotes.py`, `api/app/quotes/approve.py`, `api/app/quotes/checks.py`, tests
- Verify: RT approving twice has one effect, also when both arrive at once. An approved quote cannot go back to draft or have its reply edited. An edit with a wrong date, time, or price is refused. Approving an old version is refused. Another venue's quote returns "not found".

**1.12 Landing and request screens.** APP-FLOW 3, 4. UI-STYLE stage 1. NFR6, NFR7.
- Files: `web/app/page.tsx`, `web/app/requests/[id]/`, `web/components/`, `web/lib/`, Playwright tests
- Verify: Playwright runs "Try it" to "Approved," then each APP-FLOW state with a faked API answer. An automatic accessibility check, keyboard only, and 320 wide.

**1.13 Safe to share.** FR19, FR20, FR21. NFR3, NFR8. DESIGN 13, 17.
- Files: `api/app/demo/` (copy with week shift, cookie, cleanup of expired copies), `api/app/rate_limit.py`, `api/app/routes/demo.py`, web demo states, tests
- Verify: each visitor gets their own copy. Too many tries gives the wait message with a time. Past the daily AI limit, samples use saved results. `PUBLIC_DEMO` turns on last, after Ariya approves. Shifted samples always give 22 sessions, 3 conflicts, and $2,772 for any "today". The landing message shows the same dates.

**1.14 Finish step 1.** All of `CHECKLIST.md`, a stranger approves within 60 seconds, `MENTAL-MODEL.md` drafted, `docs/RUNBOOK.md` complete, README updated with real results only, demo video recorded by Ariya.

**1.15 Import messy data.** FR59, FR60. BACKEND-SCHEMA 3.
- Files: `api/app/imports/` (`parse.py`, `rules.py`, `load.py`), `api/app/routes/imports.py`, `api/sample_data/` (a messy customers file and a messy bookings file, all made up), tests
- The dates in the sample bookings file shift with the demo and stay clear of the sample season, so the sample always has 3 conflicts
- The file is sent as plain text, so no upload package is needed. Limits: 1 MB and 2,000 rows. Each row is loaded in its own savepoint, so one bad row never stops the rest.
- Verify: each rule in BACKEND-SCHEMA section 5 has a bad row that trips it. Counts add up to the rows in the file. The same file twice adds nothing. A booking that overlaps another is refused by `no_double_booking` and lands in the review list. Row contents never reach the logs.

**1.16 Read any request.** FR1 to FR4, FR16, FR21. DESIGN 3, 14. NFR2, NFR3.
1. Draft the 35 test cases first (1.19), so the target exists before the AI does
2. Compare current AI providers on price, free limits, tool use, embeddings, and whether they train on the data. Recommend one. **Ariya picks.** Stop if it costs money.
- Files: `api/app/ai/provider.py` (one interface), `api/app/ai/read.py`, `api/app/ai/mask.py`, `api/app/ai/prompts/` (versioned files), `fakes/` (a stand-in AI service for tests, never deployed), tests
- Verify: emails and phone numbers are masked before the AI. A missing date is marked missing, never filled in. Fixing a field makes a new quote version without calling the AI. With the fake: slow, down, junk, and limit reached each give the result in DESIGN section 14. RT trick requests cannot change prices, rules, or approvals.

**1.17 Search the policies.** FR26 (without reranking), FR27, FR28, FR29. DESIGN 5.
- Starts with the migration for `documents`, `passages`, and `quote_sources`, now that the embedding size is known
- Files: `api/policies/` (about 10 made-up Markdown files, including one old version), `api/app/search/` (`index.py`, `search.py`), tests
- Verify: RT search never returns another venue's, archived, or not yet effective documents. Rebuilding the index twice adds no copies. Recall@5 and MRR on the 10 policy questions, for meaning only and for combined.

**1.18 Reply agent and tracing.** FR11, FR12, FR18, FR28, FR29, FR31. DESIGN 3, 4, 7, 16.
- Files: `api/app/ai/agent.py`, `api/app/ai/tools.py`, `api/app/ai/runs.py`, `api/app/quotes/checks.py`, `api/app/routes/runs.py`, tests
- Verify: RT the agent stops at its limits and cannot approve, hold, or book. RT a draft with a wrong date, time, or price is blocked. RT a quote that is not word for word in its source is blocked. A question with no policy goes to the owner. Asking twice at once makes one run. The trace shows every tool call, and has no names or contact details. One real run of the sample request is recorded for "Try it."

**1.19 Evals and the gate.** DESIGN 15.
- Files: `evals/cases/` (20 requests, 10 policy questions, 5 trick messages), `evals/run.py`, `evals/grade.py` (Ariya grades replies in the terminal), `evals/grades/`, `evals/results/`, `.github/workflows/ci.yml`
- 5 requests and 2 questions stay unseen while tuning, and are reported apart
- Verify: one command prints a score per part and which cases changed since last time. A prompt broken on purpose fails the gate, then is put back. Every push uses saved AI answers. The live set runs only when asked, to stay inside the free limit.

**1.20 The other screens.** APP-FLOW 5. FR1, FR4, FR18, FR59, FR60.
- Files: `web/app/inbox/`, `web/app/new/`, `web/app/import/`, `web/app/runs/[id]/`, Playwright tests
- Verify: Playwright writes a request, finds it in the inbox, fixes a missing field, and approves. The import screen shows the review list. In the live demo, only the bundled sample file can be loaded.

**1.21 Numbers page.** FR61. BACKEND-SCHEMA 3.
- Files: views in `api/migrations/`, `api/app/routes/numbers.py`, `web/app/numbers/`, tests
- Verify: each number matches a small hand-counted data set. RT one venue never sees another's numbers through a view. No chart package: simple bars in our own components.

**1.22 CRM sync.** FR62. DESIGN 10.
- Files: `api/app/crm/`, the fake CRM in `fakes/`, tests
- Verify: approving twice sends once. No approval means nothing is sent. Down, slow, and error answers retry, then stop at 3 and show "Try again." The live demo uses a built-in stand-in, so nothing leaves FrontDesk.

**Changes from the task list above**
- JSON logs, request IDs, and `/api/health` move from 1.3 into 1.2, so they work locally first
- 1.4 runs before 1.3, so the deploy only ever ships code that passed checks. From December 30, 1.3 also waits until there is something worth showing.
- 1.12 builds the states that do not need a demo copy. The demo states ("Too many tries," "Continue your demo," "Demo expired") are finished in 1.13, where demo copies arrive.
- A short `README.md` arrives in 1.2, because the repo is public

**Required tests not in step 1:** holds, accept, swaps after approval, staff, calendars, and accept tokens in logs arrive with the step that builds them.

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
| API | `httpx` | Calls the AI provider and the CRM. Already here for tests, now also needed when running. |
| API | `langgraph` | Planned AI workflow and agent |
| API, dev | `pytest`, `hypothesis` | Tests, and random input tests (DESIGN 15) |
| API, dev | `ruff`, `mypy` | Formatting, lint, and type checks |
| Infra, step 2 | Terraform providers `hashicorp/aws`, `hashicorp/archive` | Moves the AWS setup into code (2.1) |
| Infra | Lambda Web Adapter (AWS layer) | Runs the same FastAPI app on Lambda |
| CI | Actions: `actions/checkout`, `actions/setup-node`, `astral-sh/setup-uv`, `aws-actions/configure-aws-credentials`. In step 2: `hashicorp/setup-terraform`. | Checks and deploy, pinned to exact commits |
| Docker | `pgvector/pgvector` (Postgres version matching Neon), `python:3.12-slim`, `node` LTS slim | Local database with pgvector and btree_gist, and the app containers |

Not added: an AI provider package (calls go through `httpx` unless the chosen provider makes that hard, then ask), a chart library, a file upload package, an ORM for queries, a logging library (the standard library writes JSON), a web test runner besides Playwright, and boto3 (already inside Lambda).

## Step 2: Terraform, setup, and a worker

Not planned in detail yet.

- **2.1 Terraform first.** Bring the AWS setup from `docs/AWS-SETUP.md` into `infra/` with `terraform import`, state in a private S3 bucket. Done when a plan shows no changes, pull requests show a plan, and merges apply it. Includes the Terraform lesson.
- **Then, likely:** the setup screens, rental types, fees, payment terms, a real request form for renters, the SQS queue and worker, and the test set growing to 60 requests.

## Later steps

3. Policy uploads, with files in S3, reranking, all three search methods compared on 40 questions, and the Results page
4. Safe booking: holds, the coach page, accept, swap dates, overlapping requests, sign-in and roles, and CSV upload for signed-in owners
5. The whole season: coach messages, changes in plain words (the same agent with one more tool), cancel and add sessions, balances
6. Connected mode, a second venue, the AI grader checked against human grades, then Ariya's own UI (stage 2 of `UI-STYLE.md`)
7. Real email
8. Payments
9. Coach accounts and phone app
10. Text messages
11. Social messages and connected inbox
12. AI phone calls
