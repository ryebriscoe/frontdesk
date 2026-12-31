# FrontDesk Design Document

**Owner:** Ariya Briscoe
**Status:** Draft 11 (December 30, 2026). The first release now includes the AI, data import, the Numbers page, and a CRM sync. AWS is set up by hand first and moves into Terraform in step 2. Reasons are in `DECISIONS.md`.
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
  A --> I[Import code]
  I --> D
  O --> M[CRM: a stand-in for now]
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
| Import | Load old customers and bookings, set bad rows aside | Guess a fix for a bad row, or log row contents |
| CRM sync | Send an approved quote once | Run without an approval record |

## 3. The main request, step by step

1. **Redact.** Contact fields are stored separately. Emails and phone numbers inside the message are masked before the AI sees it. (NFR3)
2. **Extract.** AI returns fixed fields plus any questions asked. Each field is stated, assumed, or missing. (FR2, FR3)
3. **Validate.** Code checks the dates, times, group size, and court. Problems go to the owner. (FR16)
4. **Schedule.** Code builds every session, finds conflicts, and picks swaps. (FR5 to FR8)
5. **Price.** Code totals it from the rate table. (FR9, FR10)
6. **Answer and compose.** The reply agent (section 4) uses read-only tools to answer the coach's questions and write the reply. It always searches the topics that apply to every rental, such as insurance and cancellation. Dates and prices are placeholders that code fills in. Rules come with a passage ID and exact quote. (FR11, FR26 to FR29)
7. **Save the trace.** Every model call and tool call is saved as it happens. (FR18)
8. **Verify.** Code runs the checks in section 7. One retry is allowed, then it goes to the owner. (FR12)
9. **Ready for review.**

Steps 4 and 5 do not depend on the AI, so correcting a field reruns them for free. (FR4)

## 4. The agent

One small agent with a short list of tools. It gets two jobs, at different times:

| Job | From step | Ends by calling |
|---|---|---|
| **Reply:** answer the coach's questions and draft the reply (FR11, FR29) | 1 | `propose_reply` |
| **Change:** "move the conflicts to Fridays and keep it under $2,800" (FR30) | 5 | `propose_schedule` |

| Tool | Gives back |
|---|---|
| `find_openings(space, date range, time window)` | Open times |
| `price_schedule(sessions)` | Total and breakdown |
| `search_rules(question)` | Passages |
| `propose_reply(text, sources, unanswered questions)` | Ends the run with a draft to check |
| `propose_schedule(sessions)`, step 5 | Ends the run with a new version to check |

**Example.** The coach asks, "Do we need insurance, and is Saturday morning open if Tuesday doesn't work?" The schedule and price are already built by code. The agent searches the rules for insurance, looks up Saturday openings, prices them, and writes a reply that cites the insurance policy.

- The server sets the venue. The agent cannot choose or change it.
- Tools only read, in a read-only database transaction. The two `propose` tools hand back a draft. They do not save, send, or approve.
- Limits (FR31): 6 tool calls. The Reply job also stops at 20 seconds, so the page gets an answer before the connection times out. The Change job gets 30.
- At a limit, it says what it could not do, and the owner gets the template reply
- It never suggests a price of its own. It can only repeat what `price_schedule` returned.
- The checks in section 7 run on every result, and the owner still approves

**Change job details:** the result is a new quote version, and the old one stays in history. After approval, the old hold stays until the new version is approved, then both switch in one transaction.

**Why an agent for the reply and not for the schedule:** the schedule steps never change, so fixed code is safer. Questions are open-ended, so choosing tools is useful.

## 5. Rules search (RAG)

**Documents.** Each demo venue has about 10 made-up documents: handbook, rental agreement, insurance policy, youth policy, cancellation policy, house rules, equipment list, parking, FAQ, and one old policy that has been replaced. They overlap on purpose, so search has to be good.

**In step 1** the documents are Markdown files in the repo, loaded with the sample gym. Search uses meaning plus keyword, without reranking, and both ways are scored on 10 questions. Uploads, PDFs, reranking, and the 40 question comparison arrive in step 3.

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
| `requesters` | Customers: name and one contact method, kept apart from the message |
| `import_batches`, `import_issues` | Each file loaded, its row counts, and the rows set aside with a reason |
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
| `outbox` | Things to deliver after an approval. The CRM sync in step 1, email in step 7. |
| `runs`, `run_steps` | Time, tokens, cost, model, and prompt version per step |
| `audit_log` | Who did what |
| `eval_cases`, `eval_runs`, `eval_results` | Published test results, loaded from the `evals/` folder. From step 3. Until then results are files in the repo and a table in the README. |
| `numbers_*` views | The SQL behind the Numbers page |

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
- A suitable space is a different active space with the same `court_size`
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

In roadmap step 1, approving saves the approval and an outbox row for the CRM, in one transaction. No court time is held or booked. Holds and links arrive in step 4.

**CRM sync, from step 1 (FR62)**
1. The outbox row can only exist if the approval does. The database enforces it.
2. After the approval is saved, the API tries to send right away. The approval never waits on the CRM or fails because of it.
3. The outbox row's ID goes with every try, so the CRM can ignore a repeat
4. A failed try waits longer each time. There is no background job yet, so due retries run when the owner opens the inbox or the request.
5. After 3 failed tries it stops, and the owner sees "Try again," which starts the count over
- Two versions behind one interface, chosen by `CRM_PROVIDER`: `demo` is built in and sends nothing, so it is what the live demo uses. `http` sends to a real address, and tests point it at the fake CRM in `fakes/`.
- It is a mock. Never call it an integration with a named CRM.

**Approve, the full version from step 4, in one database transaction**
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
| `POST /requests/{id}/draft` | Owner, staff | Read the request and draft the reply. Asking twice at once gives the same run. |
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
| `POST /imports`, `GET /imports/{id}` | Owner. In the demo, only the bundled sample files. | Load a CSV, and see what was set aside |
| `GET /numbers` | Owner, staff | The Numbers page |
| `POST /outbox/{id}/retry` | Owner | Try a failed CRM sync again |

- `POST /requests` saves and returns right away. In step 1 the page then calls `/draft`, which does the AI work in that one call and answers within 25 seconds. In step 2 the AI work moves to a separate worker (section 17), and the page checks progress instead.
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
7. **Results:** test scores, search comparison, failures (step 3)
8. **Import:** load a file, then the counts and the review list
9. **Numbers:** requests, reply speed, court use, import quality, and AI health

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
| Someone uploads real customer data to the public demo | The live demo loads only our bundled sample files. New requests there use a made-up sender, so nobody types contact details. |
| A huge or strange file | 1 MB and 2,000 rows at most, read as text only, and a cell is never run as a formula |
| A view shows another gym's numbers | Every view uses the reader's own access rules (`security_invoker`), with a test |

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
| The CRM is slow, down, or says no | The approval stands. Up to 3 tries, then "Try again." |
| An import has bad rows | Good rows load. Bad ones go to the review list. |
| Server stops mid-request | The request is marked failed after 2 minutes and can be retried |

## 15. Tests

- **Unit:** dates, time changes, conflicts, swaps, prices, status changes
- **Random input tests:** generated schedules never overlap and totals always add up
- **Database:** 20 people take the same time at once, and exactly one wins
- **Permissions:** every endpoint, tried as another venue and as staff
- **Workflow:** saved AI responses, including broken ones
- **Browser:** sample to approve to accept
- **Price rules:** changing a rate changes the next quote, and never one already sent
- **Outside services:** a small stand-in app in `fakes/` acts as the AI provider and the CRM. Tests set it to normal, slow, down, junk, or limited. It is never deployed.
- **Import:** one bad row for every rule, and the same file twice
- **Numbers:** each view against a small data set counted by hand
- **AI tests:** 35 cases in step 1 (20 requests, 10 rule questions, 5 trick messages), growing to 60 requests, 40 rule questions, and 20 coach conversations. Run on demand.

Every push runs everything except the live AI tests. Case files live in the repo. Keep about a quarter unseen while tuning prompts, and report that group separately. In step 1 that is 5 requests and 2 rule questions. At full size it is 20 and 10.

**Evals and human grading.** A development tool in the `evals/` folder. It is never part of the live app.

1. **Collect:** AI outputs from test runs, saved as files
2. **Grade:** Ariya grades each one with a local tool, on a rubric: details read correctly, right policy, tone, and safe. He writes the expected answer for any it got wrong.
3. **Save:** grades are files in the repo, so every change is reviewable in git
4. **Analyze:** group the failures by cause, fix the biggest group first, and run again
5. **AI grader (step 6):** an AI scores the same outputs on the same rubric. Its agreement with Ariya's grades is measured. It is used for quick checks only where agreement is high.
6. **Publish:** scores, failure groups, and grader agreement go in the README from step 1, and on the results page from step 3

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

**Eval gate (from task 1.19).** Every pull request scores the saved AI answers. One that changes a prompt, the model, or search settings must also include a fresh live run, started by hand to stay inside the free limit, and shows its scores next to `main`'s. Ariya sets the limit after the first real scores. A drop past the agreed limit blocks the merge, like a failing test.

## 16. Ops: running it in production

Ops means knowing what the live system is doing, getting told when it breaks, and fixing it calmly. Everything here uses free AWS limits.

**From step 1**
- **Logs:** one JSON line per event, with a request ID that follows a request through the web app, API, and database. No names or contact details (NFR3). Kept 14 days in CloudWatch.
- **Health check:** `GET /api/health` checks the API and database. Every deploy calls it, and a failed check rolls the API back to the last working version.
- **Alarms:** CloudWatch emails Ariya when API errors rise or responses get slow
- **Runbook:** `docs/RUNBOOK.md` says what to do when the site is down, the kill switch fires, Neon runs out of free hours, or the AI limit is hit
- **Postmortems:** after anything breaks, a short write-up: what happened, why, and the test or alarm that now catches it

**With the AI, in step 1**
- **AI tracing:** every AI step saves its time, tokens, cost, model, and prompt version in `runs` and `run_steps`. The "How it works" screen shows them.
- **Prompt versions:** prompts are files in the repo with a version, so any result can be traced to the exact prompt

**From step 2**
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
  G[GitHub Actions] -->|deploys| C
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

**Why no queue in step 1:** one visitor waiting up to 25 seconds for one draft works without one, and it is one less thing to run. The limits are 20 seconds for the agent and 25 for the whole call. Check CloudFront's own wait limit in 1.3.

**Why a queue in step 2:** Lambda stops when it sends its answer, so AI work cannot keep going in the background. The API puts a job in the queue, answers right away, and the worker does the rest. A job may arrive twice, so running it twice must give one result.

**AWS setup in step 1: by hand, once**
- AWS CLI commands, each one shown to Ariya before it runs
- Every command goes in `docs/AWS-SETUP.md` in order, with names, region, and settings. No account ID or secret. If it is not in that file, it did not happen.
- GitHub Actions still does every deploy: publish a new Lambda version, upload the web files, clear the CloudFront cache, check health, roll back if it fails

**AWS setup from step 2: Terraform (task 2.1)**
- `terraform import` brings each piece from `docs/AWS-SETUP.md` into `infra/`. Done when a plan shows no changes. After that, nothing is changed by hand.
- Terraform keeps its record of what exists (the state file) in a private, versioned S3 bucket with S3 locking (`use_lockfile`), so two runs can never change things at once. No DynamoDB table.
- On a pull request, GitHub Actions runs `terraform plan` and shows what would change. On merge to `main`, it runs `terraform apply`, uploads the web files, and clears the CloudFront cache.

**AWS rules, always**
- GitHub Actions signs in with a short-lived role (OIDC). No AWS keys are stored anywhere.
- Each function's role can reach only what it needs
- The account has no root login. Ariya signs in with an AWS Builder ID that has two-step sign-in. The CLI and Terraform use `aws login`, which gives short-lived credentials and stores no keys.
- No load balancer, NAT gateway, RDS, or always-on server. Those bill every hour.
- Use the Paid account plan. The $0 CloudFront plan needs it, and the Free plan closes the account after 6 months, which would take the demo down. Free Tier credits cover small charges in the first year.

**Spending cap: $0 until Ariya says otherwise**
- Everything stays inside always-free limits or $0 plans: Lambda, SQS, CloudFront flat-rate Free, Parameter Store standard, and CloudWatch free logs
- One budget alert at $1, set before the first deploy
- **Kill switch:** the $1 budget triggers a small function that sets every FrontDesk Lambda's concurrency to 0, so the API stops until Ariya turns it back on. Budget data updates a few times a day, so this is a backstop, not an instant stop.
- A limit on how many copies of each Lambda can run at once, and logs kept 14 days. New accounts may have an account limit too low to set this. If so, Ariya asks AWS for a higher limit (free), and the account limit is the cap until then.
- **Protection from the first deploy.** Until per-visitor limits and the daily AI limit work (task 1.13), `PUBLIC_DEMO` is off and the live API answers only `/api/health`. Everything else says "not found." It is protected by the Lambda limit above, the CloudFront plan's rate rule if the plan includes one, and a health check that reuses its database result for 30 seconds, so repeated calls cannot keep Neon awake. The API refuses to start with `PUBLIC_DEMO` on and no `AI_DAILY_LIMIT`.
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
| AWS | Lambda Web Adapter. Terraform (AWS provider) from step 2. | TBD in 1.3. Terraform 1.17.3 is installed, used in 2.1. |
| Talking to the database | psycopg 3 with psycopg-pool, in plain SQL | psycopg 3.3.10, psycopg-pool 3.3.4 |
| Migrations | Alembic, with hand-written SQL | Alembic 1.20.1 (SQLAlchemy 2.1.10) |
| AI workflow and search | LangGraph, pgvector | TBD in 1.16 and 1.17 |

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
| `PUBLIC_DEMO` | Opens the live API past `/api/health`. Off unless set to `true`. Always on locally. | 1.3 |
| `CRM_PROVIDER`, `CRM_URL` | `demo` (built in, sends nothing) or `http`, and where to send | 1.22 |
| `QUEUE_URL` | The SQS queue for AI work | Step 2 |
| `POLICY_BUCKET` | The S3 bucket for policy files | Step 3 |
| `AI_PROVIDER`, `AI_MODEL`, `AI_EMBED_MODEL`, `AI_API_KEY`, `AI_DAILY_LIMIT` | Which AI to use, its key, and the daily cap | 1.16 |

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
| By hand first, then Terraform | Terraform from the first deploy | Gets the AI work live sooner. The written steps make the move to Terraform a clean import. |
| Stand-in CRM | A real CRM account | Free, sends nothing, and can be broken on purpose in tests |
| SQL views for the Numbers page | Math in Python, or a BI tool | One place for each number, easy to check, and the SQL is visible |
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
- Step 1 is big. If it runs late, cut the CRM sync first (`ROADMAP.md`).
- A setup done by hand can drift from its notes. That is why every step is written down and 2.1 comes right after launch.
- This is a lot for one person. Finish each milestone before starting the next.

## 22. Approval

- [ ] Ariya approves Draft 11. Next is checkpoint C in `ROADMAP.md`.
