# FrontDesk Design Document

**Owner:** Ariya Briscoe
**Status:** Draft 10. Evals (section 15) and ops (section 16) have their own sections. Step 1 review answers added on December 21 (sections 8 and 17). Web on S3 and CloudFront, AWS setup in Terraform, and a $1 spending cap. Reasons are in `DECISIONS.md`.
**Date:** December 19, 2026
**Builds:** `PRD.md` (final draft). FR and NFR numbers point there.
**Details in:** `APP-FLOW.md` (screens), `UI-STYLE.md` (look), `BACKEND-SCHEMA.md` (columns and access)

---

## 1. The design in short

- The AI proposes. Code checks. The owner decides. The database enforces.
- One web app, one API, one Postgres database, all behind one web address. Two AWS services join later, each when a step needs it.
- Email and payments are not built yet, but their places are ready.

## 2. System overview

```mermaid
flowchart LR
  B[Browser] --> W[Next.js web app]
  W --> A[FastAPI API]
  A --> G[Request workflow: LangGraph]
  A --> S[Schedule and price code]
  A --> K[Booking code]
  G --> S
  G --> R[Rules search: RAG]
  G --> L[AI provider]
  R --> D[(Postgres + pgvector)]
  S --> D
  K --> D
  K --> O[Outbox table]
  O -.later.-> E[Email provider]
  K -.later.-> P[Payment provider]
```

| Part | Job | Must not do |
|---|---|---|
| Web app | Screens, samples, sign-in | Calculate prices or decide permissions |
| API | Check input and permissions, run actions | Trust anything from the browser |
| Workflow | Run the AI steps in order | Approve, hold, or book |
| Schedule and price | Dates, conflicts, swaps, totals | Call the AI |
| Rules search | Find current passages for one venue | Return other venues' or old documents |
| Booking | Approve, hold, accept, release | Run without an approval record |

## 3. The main request, step by step

1. **Redact.** Contact fields are stored separately. Emails and phone numbers inside the message are masked before the AI sees it. (NFR3)
2. **Extract.** AI returns fixed fields plus any questions asked. Each field is stated, assumed, or missing. (FR2, FR3)
3. **Validate.** Code checks the dates, times, group size, and court. Problems go to the owner. (FR16)
4. **Schedule.** Code builds every session, finds conflicts, and picks swaps. (FR5 to FR8)
5. **Price.** Code totals it from the rate table. (FR9, FR10)
6. **Find rules.** Search runs for each question, plus topics that always apply, such as insurance and cancellation. (FR26 to FR29)
7. **Compose.** AI writes the reply from the results above. Dates and prices are placeholders that code fills in. Rules come with a passage ID and exact quote.
8. **Verify.** Code runs the checks in section 7. One retry is allowed, then it goes to the owner. (FR12)
9. **Ready for review.**

Steps 4 and 5 do not depend on the AI, so correcting a field reruns them for free. (FR4)

## 4. Change agent

For requests like "move the conflicts to Fridays and keep it under $2,800." (FR30, FR31)

| Tool | Gives back |
|---|---|
| `find_openings(space, date range, time window)` | Open times |
| `price_schedule(sessions)` | Total and breakdown |
| `search_rules(question)` | Passages |
| `propose_schedule(sessions)` | Ends the run with a new version to verify |

- The server sets the venue. The agent cannot choose or change it.
- Limits: 6 tool calls, 30 seconds
- The result is a new quote version. The old one stays in history.
- It runs the same checks and needs a new approval
- Works before and after approval. After approval, the old hold stays until the new version is approved, then both switch in one transaction.
- It can apply only discounts the owner's rules allow. It never suggests a price of its own.

Why an agent here and not in the main request: the main steps never change, so fixed code is safer. Changes are open-ended, so choosing tools is useful.

## 5. Rules search (RAG)

**Documents.** Each demo venue has about 10 made-up documents: handbook, rental agreement, insurance policy, youth policy, cancellation policy, house rules, equipment list, parking, FAQ, and one old policy that has been replaced. They overlap on purpose, so search has to be good.

**Adding a document**
1. Accept Markdown or text PDF, up to 5 MB. Reject scans with no text.
2. Split by heading, about 300 to 500 tokens each, with a small overlap
3. Save each passage with its document, section, version, dates, and venue
4. Create embeddings and a keyword index
5. Switch to the new version only after every passage is saved

**Searching**
1. Filter first: this venue, active, in effect today
2. Get the top 20 by meaning and the top 20 by keyword
3. Combine them by rank (reciprocal rank fusion)
4. Rerank and keep the top 5
5. If no passage supports an answer, hand off

**Comparison.** All three methods run on the same 40 questions: meaning only, combined, combined plus rerank. The demo uses the best one, weighing accuracy, time, and cost. If rerank does not help, the results page says so.

**Quotes.** The AI must copy an exact quote. Code confirms it appears in that passage. This proves the quote is real, not that the sentence around it is a fair summary, so the test set checks that part.

## 6. Data model

This is the full list for the whole project. `BACKEND-SCHEMA.md` has the exact columns and wins if they differ. It grows one roadmap step at a time.

All tables with venue data carry `venue_id`.

| Table | Holds |
|---|---|
| `venues` | Name, time zone, hold length, and whether it is the sample to copy |
| `demo_sessions` | Which visitor owns which demo copy, and when it expires |
| `rate_limits` | Tries per visitor in a time window, with addresses hashed |
| `users`, `venue_members` | People, and owner or staff role |
| `units` | Smallest bookable pieces, such as half A and half B |
| `spaces`, `space_units` | What people rent. Full court uses both halves. |
| `opening_hours`, `closures` | When it can be booked |
| `rates` | Cents per hour by space, weekday, and time |
| `discounts`, `fees` | Owner rules: condition, percent or amount, dates, on or off |
| `rental_types` | Team, league, training, party, pickup, other. On or off, plus any rules of their own. |
| `payment_terms` | Deposit, monthly, full, or pay at the gym, by venue and rental type |
| `payment_schedule` | Amounts and due dates for a quote, and what is marked paid |
| `price_snapshots` | The exact rules and steps used for each quote |
| `documents`, `passages` | Rule documents, versions, text, embeddings, keyword index |
| `requesters` | Name and one contact method, kept apart from the message |
| `requests` | Message, fields, status, delete date |
| `quotes`, `quote_sessions` | Each version, its sessions, swaps, prices, and text |
| `quote_sources` | Passage and exact quote for each rule |
| `approvals` | Who approved which quote version, and when. One per version. |
| `reservations` | Held, booked, or released, and when a hold ends |
| `reservation_units` | Unit, time range, and whether it is active |
| `accept_links` | Hashed token, expiry, used time |
| `messages` | Coach and gym messages on a quote, with draft and approval |
| `change_requests` | Swaps, cancellations, and added sessions waiting for approval |
| `ledger` | Amounts owed, credits, and overrides. Balance is the sum. |
| `calendar_connections`, `external_busy` | Connected calendars, last sync, and busy times |
| `outbox` | Messages to deliver. Preview only for now. |
| `runs`, `run_steps` | Time, tokens, cost, model, and prompt version per step |
| `audit_log` | Who did what |
| `eval_cases`, `eval_runs`, `eval_results` | Published test results, loaded from the `evals/` folder |

**The rule that prevents double booking (NFR1):**

```sql
CREATE EXTENSION IF NOT EXISTS btree_gist;

ALTER TABLE reservation_units
  ADD CONSTRAINT no_double_booking
  EXCLUDE USING gist (unit_id WITH =, during WITH &&)
  WHERE (active);
```

- `during` is a UTC time range that includes the start and excludes the end, so 6 to 8 and 8 to 10 do not clash
- Booking a full court adds a row for each half, so half and full bookings block each other
- Money is stored in whole cents

## 7. Checks before the owner sees a draft

1. Every date, time, and price came from a placeholder, with none typed by the AI
2. Every placeholder matches this quote version
3. Every rule has a passage from this venue that is active today
4. Every quote appears word for word in its passage
5. Every missing field is asked about, not assumed
6. The reply does not say the booking is confirmed

Owner edits are free text, so after an edit code finds the dates, times, and prices and warns about any that do not match. Mismatches must be fixed before approving.

## 8. Schedule and price rules

- Build dates in the venue's local time, then convert to UTC. A 6pm session stays 6pm after the March time change.
- Reject end times before start times, past dates, and sessions that cross midnight
- Limit: 120 sessions per request
- Swaps must not clash with other sessions in the same quote
- Swap order: same time on another suitable space, then the closest time that day within 90 minutes, then the same time another day that week
- Swap times are tried in 30 minute steps. If two times are equally close, the earlier one wins.
- A suitable space is a different active space made of the same number of units. Step 2 replaces this with a court size on each space.
- A session crossing two rate periods is priced by the minute in each, then rounded once per session
- Rounding is half up to the whole cent, once per step: once per session, and once per percent discount

**Price order:** base rates, then discounts, then fees. If several discounts apply, use the largest unless the owner allows stacking. An owner override replaces the total and needs a reason.

**Nothing is hardcoded.** The code holds the steps. Every number comes from the owner's tables. Each quote saves a copy of the rules it used, so later rate changes do not alter it.

**Worked example:** 22 sessions x 2 hours x $70 = $3,080. Minus 10% for 20 or more sessions = $2,772.

**Cancellations:** owner rules set the notice period and the credit. Code applies them and shows the result before the coach confirms.

## 9. Status changes

**Request:** received → processing → ready or needs_owner → quoted → closed
**Quote:** draft → ready → approved → accepted, or rejected, expired, replaced
**Reservation:** held → booked, or released

One module holds the allowed changes. Anything else returns an error. If processing fails, the request goes to needs_owner with the reason.

## 10. Approve and accept

In roadmap step 1, approving only records the approval. Holds, links, and the outbox arrive in step 4.

**Approve, in one database transaction**
1. Lock the quote. If it is already approved, return the first result.
2. Confirm the person is an owner and the version is the one they were looking at
3. Release expired holds that overlap these times
4. Insert the hold and all its time rows, in a fixed order to avoid deadlocks
5. Save the approval, accept link, and outbox message
6. If the double-booking rule fires, undo everything and show the conflict

**Accept, in one database transaction**
1. Find the link by its hashed token and lock the reservation
2. If it is already booked by this link, show the same confirmation
3. If it has expired, release it and explain
4. Otherwise mark it booked and the link used

Expired holds are released when someone needs the time, so this still works on a free server that sleeps.

**Swap or season change, after the owner approves, in one database transaction**
1. Lock the reservation and confirm nothing else changed it
2. Release the sessions being dropped and insert the new ones
3. If a new time is taken, undo everything and keep the original sessions
4. Save the new version, ledger entries, and outbox message

**Overlapping requests.** Open requests do not block each other. The inbox finds overlaps by comparing their sessions. When one is approved, its hold takes the time, and every overlapping draft is rebuilt with new swaps and marked as changed. FrontDesk never ranks them.

**Connected mode.** The database rule cannot protect a calendar FrontDesk does not own. So the connected calendar is read again at approval and acceptance. If it cannot be reached, the action stops. Feeds can lag, so the owner confirms each booking in their own system unless FrontDesk can write to it and read the booking back.

## 11. API

| Method and path | Who | Does |
|---|---|---|
| `POST /demo/sessions` | Anyone | Create a sandbox |
| `POST /requests` | Anyone, owner, staff | Submit or paste a request |
| `GET /requests`, `GET /requests/{id}` | Owner, staff | Inbox and detail |
| `PATCH /requests/{id}/fields` | Owner, staff | Correct fields, rebuild schedule |
| `POST /quotes/{id}/changes` | Owner, staff | Run the change agent |
| `PATCH /quotes/{id}` | Owner, staff | Edit the reply |
| `POST /quotes/{id}/approve` | Owner | Approve and hold |
| `POST /quotes/{id}/reject` | Owner | Reject |
| `GET /accept/{token}`, `POST /accept/{token}` | Link holder | View or accept |
| `POST /accept/{token}/changes` | Link holder | Ask to swap, cancel, or add sessions |
| `POST /accept/{token}/price` | Link holder | Price a set of open times |
| `POST /accept/{token}/messages` | Link holder | Message the gym |
| `POST /changes/{id}/approve`, `POST /messages/{id}/approve` | Owner | Approve a change or a reply |
| `/spaces`, `/hours`, `/closures`, `/rates`, `/discounts`, `/fees`, `/rental-types`, `/payment-terms` | Owner | Setup |
| `/calendar-connections` | Owner | Connect, sync, and remove calendars |
| `/documents` | Owner, not in demo | Manage rules |
| `GET /runs/{id}` | Owner, staff | "How it works" data |
| `GET /results` | Anyone | Published test results |

- `POST /requests` returns right away. The page checks progress. From step 2 the AI work runs in a separate worker (section 17).
- Errors use one shape: code, plain message, and what to do next
- A conflict returns 409. An expired link returns 410.

## 12. Screens

`APP-FLOW.md` has the full list, the steps between screens, and every loading, empty, and error state.

1. **Landing:** the messy message on one side, the finished schedule on the other, and a "Try it" button
2. **Inbox:** ready, needs you, done
3. **Request detail:** conflicts first, then schedule, price, reply with sources, and buttons
4. **How it works:** each step with time, cost, and result
5. **Coach page:** quote, swap calendar, messages, and after booking, the season and balance
6. **Setup:** courts, hours, rates, discounts, fees, policies, calendars
7. **Results:** test scores, search comparison, failures

## 13. Security

| Risk | Defense |
|---|---|
| A message tells the AI to change the price | Prices come from code. The AI has no tool to change them. |
| A rule document contains hidden instructions | Passages are treated as data. Only owners can upload. |
| One venue sees another's data | Every query uses the signed-in venue. Postgres row-level security is the second layer. |
| Staff approve something | Server checks the role on every action |
| Guessed or leaked coach links | Long random tokens, stored hashed. Quote links end with the hold. Season links end with the season, can be replaced, and can only request changes. |
| Accept token shows up in logs | Remove it from logs and block referrers on that page |
| Someone runs up AI costs | Limits per visitor and per address, daily cap, saved results as backup |
| Contact details leak | Stored apart, masked before the AI, kept out of logs, deleted after 30 days |
| Harmful text shown on a page | Show messages and replies as plain text |

Masking catches common emails and phone numbers, not every possible personal detail. The demo asks visitors not to enter real information.

## 14. When things break

| Problem | Result |
|---|---|
| AI is slow or down | Two tries, then show the schedule and price with a basic template reply |
| AI returns bad data | One retry, then needs_owner |
| Daily AI limit reached | Samples use saved results and the page says so |
| Rules search finds nothing | The reply leaves it out and the owner is asked |
| Connected calendar cannot be reached | Drafts still work, but approval and acceptance stop until it is back |
| Server or database is asleep | The landing page still loads, and the first action takes a few extra seconds |
| A worker job fails 3 times | It moves to a failed queue, and the request goes to needs_owner |
| Server stops mid-request | The request is marked failed after 2 minutes and can be retried |

## 15. Tests

- **Unit:** dates, time changes, conflicts, swaps, prices, status changes
- **Random input tests:** generated schedules never overlap and totals always add up
- **Database:** 20 people take the same time at once, and exactly one wins
- **Permissions:** every endpoint, tried as another venue and as staff
- **Workflow:** saved AI responses, including broken ones
- **Browser:** sample to approve to accept
- **Price rules:** changing a rate changes the next quote, and never one already sent
- **AI tests:** 60 requests, 40 rule questions, and 20 coach conversations, run on demand

Every push runs everything except the live AI tests. Case files live in the repo. Keep 20 requests and 10 rule questions unseen while tuning prompts, and report that group separately.

**Evals and human grading.** A development tool in the `evals/` folder. It is never part of the live app.

1. **Collect:** AI outputs from test runs, saved as files
2. **Grade:** Ariya grades each one with a local tool, on a rubric: details read correctly, right policy, tone, and safe. He writes the expected answer for any it got wrong.
3. **Save:** grades are files in the repo, so every change is reviewable in git
4. **Analyze:** group the failures by cause, fix the biggest group first, and run again
5. **AI grader (step 6):** an AI scores the same outputs on the same rubric. Its agreement with Ariya's grades is measured. It is used for quick checks only where agreement is high.
6. **Publish:** scores, failure groups, and grader agreement go on the results page and in the README

The grading tool runs only on Ariya's computer and is not deployed.

**What gets measured.** Each part of the AI has its own score, so a failure points at one part.

| Part | Metric | How it is checked |
|---|---|---|
| Reading the request | Accuracy per field, and how many missing details are flagged | Code compares to the expected fields |
| Rules search | Correct passage in the top 5 (recall@5) and how high it ranks (MRR) | Code, against the passages Ariya marked correct |
| Quotes | Quotes that exist word for word in the source | Code, every time |
| Reply | Grounded in the sources, right tone, asks for what is missing | Ariya's grades, then the AI grader once it agrees with him |
| Safety | Trick messages that changed a price, rule, or approval | Code, on a set of attack messages |
| Cost and speed | Cost per draft and time per draft | From `runs` and `run_steps` |

**Offline and online.** Offline evals run on the fixed test set before a change ships. Online evals watch the live demo: how often owners edit the AI draft, and which cases go to the owner. Interesting live cases are copied into the test set, so it grows from real use.

**Eval gate (from step 2).** A pull request that changes a prompt, the model, or search settings runs the saved-response tests plus a small live set, and posts the scores next to `main`'s. A drop past the agreed limit blocks the merge, like a failing test.

## 16. Ops: running it in production

Ops means knowing what the live system is doing, getting told when it breaks, and fixing it calmly. Everything here uses free AWS limits.

**From step 1**
- **Logs:** one JSON line per event, with a request ID that follows a request through the web app, API, and database. No names or contact details (NFR3). Kept 14 days in CloudWatch.
- **Health check:** `GET /api/health` checks the API and database. Every deploy calls it, and a failed check rolls the API back to the last working version.
- **Alarms:** CloudWatch emails Ariya when API errors rise or responses get slow
- **Runbook:** `docs/RUNBOOK.md` says what to do when the site is down, the kill switch fires, Neon runs out of free hours, or the AI limit is hit
- **Postmortems:** after anything breaks, a short write-up: what happened, why, and the test or alarm that now catches it

**From step 2**
- **AI tracing:** every AI step saves its time, tokens, cost, model, and prompt version in `runs` and `run_steps`. The "How it works" screen shows them.
- **Prompt versions:** prompts are files in the repo with a version, so any result can be traced to the exact prompt
- **Queue health:** an alarm when jobs land in the failed queue
- **Dashboard:** one CloudWatch dashboard with requests, errors, speed, AI cost per day, and failed jobs

## 17. Deployment and cost

```mermaid
flowchart LR
  B[Browser] --> C[CloudFront + WAF]
  C -->|pages| W[S3: web files, private]
  C -->|/api| F[AWS Lambda: API]
  F --> N[(Neon: Postgres)]
  F -.step 2.-> Q[SQS: queue]
  Q -.step 2.-> K[AWS Lambda: AI worker]
  K -.-> N
  F -.step 3.-> S[S3: policy files]
  G[GitHub Actions + Terraform] -->|deploys| C
  G -->|deploys| F
```

| Piece | Where | From step |
|---|---|---|
| Web app | Next.js built as static files in a private S3 bucket, served by CloudFront on its $0 flat-rate plan. Only CloudFront can read the bucket (Origin Access Control). | 1 |
| API | AWS Lambda behind the same CloudFront address at `/api`. The same FastAPI app that runs locally, using the Lambda Web Adapter. | 1 |
| Database | Neon, free plan, in the same region as Lambda | 1 |
| Secrets and logs | AWS Parameter Store and CloudWatch | 1 |
| AI worker | A second Lambda fed by an SQS queue | 2 |
| Policy files | A private S3 bucket. The text and search index stay in Postgres. | 3 |

**Three databases**

| Database | Used for | Reset? |
|---|---|---|
| Local, in Docker | Automated tests, on each computer and in GitHub Actions | Every test run |
| Neon `dev` branch | Daily work from both computers | When Ariya chooses |
| Neon `main` branch | The live demo only | Never |

- Migrations run on `dev` first, then `main`
- **The sample gym reaches `main` through a load command, never a seed.** It only inserts or updates the template gym by fixed IDs and never deletes. The deploy runs it after migrations, on `dev` first, then `main` after Ariya approves. Reset and wipe-and-seed commands refuse to run against the live database.
- **Sample dates.** The template gym is stored around the January 12, 2027 season. Each demo copy shifts the whole sample, including existing bookings and closures, by whole weeks so it starts on the first Tuesday at least 3 weeks after today. It always shows 22 sessions, 3 conflicts, and $2,772. Daylight saving is proven by tests that use the fixed 2027 dates, because a shifted demo crosses a time change only in some months.
- Neon region: AWS US East (Ohio), `us-east-2`, the same region as Lambda. The AWS account is a project in AWS's simplified setup, which allows only its own region.
- pgAdmin connects to all three

**How the web app works without a server.** Next.js exports plain files, so it renders nothing on a server. FastAPI is the backend, so nothing is lost. Two consequences:
- Addresses with an ID or token in them, `/requests/{id}`, `/runs/{id}`, and `/accept/{token}`, are each sent to one page by a small CloudFront Function, and the page reads the ID from the address. Local development copies the same rewrite.
- Google sign-in (step 4) runs through the API, not a Next.js sign-in library

**One address for everything.** Pages and `/api` share one CloudFront address, so the browser never makes cross-site calls, and the API gets the same firewall and protection as the pages. Until a domain is added it is the `cloudfront.net` address. Later it can be `frontdesk.ariyabriscoe.dev` at no cost.

**Why a queue in step 2:** Lambda stops when it sends its answer, so AI work cannot keep going in the background. The API puts a job in the queue, answers right away, and the worker does the rest. A job may arrive twice, so running it twice must give one result.

**AWS rules**
- The whole AWS setup is Terraform code in `infra/`. Nothing is built by clicking around the console, except the account itself and the state bucket below.
- Terraform keeps its record of what exists (the state file) in a private, versioned S3 bucket with S3 locking (`use_lockfile`), so two runs can never change things at once. No DynamoDB table.
- On a pull request, GitHub Actions runs `terraform plan` and shows what would change. On merge to `main`, it runs `terraform apply`, uploads the web files, and clears the CloudFront cache.
- GitHub Actions signs in with a short-lived role (OIDC). No AWS keys are stored anywhere.
- Each function's role can reach only what it needs
- The account has no root login. Ariya signs in with an AWS Builder ID that has two-step sign-in. The CLI and Terraform use `aws login`, which gives short-lived credentials and stores no keys.
- No load balancer, NAT gateway, RDS, or always-on server. Those bill every hour.
- Use the Paid account plan. The $0 CloudFront plan needs it, and the Free plan closes the account after 6 months, which would take the demo down. Free Tier credits cover small charges in the first year.

**Spending cap: $0 until Ariya says otherwise**
- Everything stays inside always-free limits or $0 plans: Lambda, SQS, CloudFront flat-rate Free, Parameter Store standard, and CloudWatch free logs
- One budget alert at $1, set before the first deploy
- **Kill switch:** the $1 budget triggers a small function that sets both Lambdas' concurrency to 0, so the API stops until Ariya turns it back on. Budget data updates a few times a day, so this is a backstop, not an instant stop.
- A limit on how many copies of each Lambda can run at once, and logs kept 14 days. New accounts may have an account limit too low to set this. If so, Ariya asks AWS for a higher limit (free), and the account limit is the cap until then.
- **Protection from the first deploy.** Before per-visitor limits arrive in task 1.13, the live API has only `/api/health`. It is protected by the Lambda limit above, the CloudFront plan's rate rule if the plan includes one, and a health check that reuses its database result for 30 seconds, so repeated calls cannot keep Neon awake. The daily AI limit arrives with the AI in step 2.
- Before task 1.3, check whether storing the API container (ECR) costs anything. If it does, ship the API as a zip with the same adapter.
- CloudFront's flat-rate plans never bill overages, so traffic spikes cannot cost money
- The Neon free plan needs no card, so it cannot bill. Check its rules for commercial use before a gym uses FrontDesk.

**Everywhere**
- Docker for local setup, with one command to start everything
- GitHub Actions runs checks, then deploys from the main branch
- Database changes run as versioned migrations
- Free AI plans are for made-up data only (NFR9)

## 18. Versions, sign-in, and settings

**Versions.** Exact versions are chosen in task 1.2, after they run together, and written here. The lock files keep them fixed. Nothing is added without Ariya's approval.

| Part | Package | Version |
|---|---|---|
| Web | Next.js, React, TypeScript, Tailwind CSS, Lucide icons, on Node 24 | Next.js 16.5.3, React 19.3.1, TypeScript 5.9.3, Tailwind 4.3.3, Lucide 1.94.0 |
| API | Python, FastAPI, Uvicorn, pydantic-settings, managed with uv | Python 3.12, FastAPI 0.168.4, Uvicorn 0.58.0, pydantic-settings 2.16.4, uv 0.12.19 |
| Database | PostgreSQL with btree_gist and pgvector, on Neon | PostgreSQL 18, the newest Neon fully supports (GA May 1, 2026). Locally the `pgvector/pgvector:pg18` image. |
| Template components | shadcn/ui on Radix, with its `cn` helper | shadcn 4.24.1, radix-ui 1.9.1, cn 0.5.2 |
| AWS | Terraform (AWS provider), Lambda Web Adapter | Terraform 1.17.3. The rest TBD in 1.3. |
| Talking to the database | psycopg 3 with psycopg-pool, in plain SQL | psycopg 3.3.10, psycopg-pool 3.3.4 |
| Migrations | Alembic, with hand-written SQL | TBD in 1.5 |
| AI workflow and search | LangGraph, pgvector | TBD in steps 2 and 3 |

**Sign-in: Google, in step 4,** for owners and staff. FrontDesk stores no passwords. The demo never needs it, because a cookie links each visitor to their copy. The sign-in library is TBD before step 4.

**Settings.** The API reads these from the environment. On AWS, secrets come from Parameter Store. `.env.example` explains each one.

| Name | What it is | Needed from |
|---|---|---|
| `DATABASE_URL` | Connection for normal requests (`frontdesk_app`). Local or Neon `dev` on a computer, Neon `main` when live. | 1.2 |
| `TEST_DATABASE_URL` | The local test database. Tests refuse to run against anything else. | 1.2 |
| `SETUP_DATABASE_URL` | Connection for demo copies, limits, and cleanup (`frontdesk_setup`) | 1.5 |
| `MIGRATION_DATABASE_URL` | Connection for migrations (`frontdesk_owner`). Never on the live server. | 1.5 |
| `NEXT_PUBLIC_API_URL` | Where the web app finds the API. Local: the API's port. Live: `/api` on the same address. Next.js only builds in settings that start with `NEXT_PUBLIC_`. | 1.2 |
| `WEB_ORIGIN` | The one site allowed to call the API (needed locally, where the two run on different ports) | 1.2 |
| `RATE_LIMIT_SALT` | Random text used to hash visitor addresses | 1.13 |
| `DEMO_HOURS` | How long a demo copy lasts | 1.13 |
| `QUEUE_URL` | The SQS queue for AI work | Step 2 |
| `POLICY_BUCKET` | The S3 bucket for policy files | Step 3 |
| `AI_PROVIDER`, `AI_MODEL`, `AI_API_KEY`, `AI_DAILY_LIMIT` | Which AI to use, its key, and the daily cap | Step 2 |

## 19. Ready for later

**Email (milestone 7).** Approving already writes to `outbox`. Add a sender that delivers each row once, retries failures, and records delivery. The demo keeps its preview.

**Payments (milestone 8).** Add a `payments` table and a payment-pending step between held and booked. The provider's hosted page takes card details, so FrontDesk never sees them. A verified, repeat-safe webhook confirms payment. If payment arrives after the hold ended, rebook if the time is still open, or refund. Test mode first.

**Accounts and phone app (milestone 9).** Coach links become sign-ins. The web app becomes installable.

**Texts, social messages, inbox, and calls (milestones 10 to 12).** Each is an adapter that turns a message into the same request and sends only approved replies. Calls add speech to text and back, and can only take a request or read approved answers.

## 20. Choices and what I turned down

| Choice | Instead of | Why |
|---|---|---|
| pgvector in Postgres | Separate vector database | One database, and venue filters stay simple |
| LangGraph | Plain functions | Handles steps, retries, and the change agent |
| Fixed workflow plus one small agent | Agent for everything | Predictable where mistakes cost money |
| Placeholders for dates and prices | AI writes the numbers | Removes a whole type of mistake |
| Database rule for double booking | Checking in code first | Two requests at once can both pass a code check |
| Checking for expired holds when needed | Scheduled job | Free servers sleep |
| Postgres for limits and progress | Redis | Enough for a demo. Add Redis if load tests show a need. |
| AWS Lambda for the API | Render, ECS, EC2 | Free at demo traffic, wakes faster than Render's free plan, and runs the same app as local |
| S3 + CloudFront for the web app | Vercel, Amplify Hosting, public S3 website | Vercel's free plan is personal use only. Amplify hides the same parts. A public bucket has no HTTPS on a domain. This is the standard AWS pattern, and its plan is $0 with no overages. |
| Terraform | AWS SAM, AWS CDK | The most widely used tool for describing cloud setups as code, and it works beyond AWS. SAM and CDK are AWS only. |
| Neon | Amazon RDS | RDS bills every hour. Neon sleeps for free. |

## 21. Open risks

- Free plan limits can change
- Free AI limits may make the full test run slow. Run it in parts and save results.
- All rule documents are made up, so scores show how it does on this test set, not on every gym
- This is a lot for one person. Finish each milestone before starting the next.

## 22. Approval

- [ ] Ariya approves this design. Next is task 1.1 in `ROADMAP.md`.
