# FrontDesk PRD (Product Requirements Document)

**Owner:** Ariya Briscoe
**Status:** Final draft, updated December 30, 2026: data import, the Numbers page, and CRM sync added (FR59 to FR62), and the AI moved into the first release.
**Date:** December 19, 2026
**Related:** `DESIGN.md` (how it is built), `APP-FLOW.md` (screens), `UI-STYLE.md` (look), `BACKEND-SCHEMA.md` (tables), Court rental booking dataset (the research)

---

## 1. Summary

FrontDesk runs court rentals for gyms, from the first message to the last session. It is open to anyone the gym wants to rent to: teams, leagues, trainers, parties, and pickup groups. It is built around the hardest request, a team's whole season.

A coach writes in their own words. FrontDesk checks every date, works out the price from the gym's own rules, answers questions from the gym's own policies, and prepares a reply. The owner approves it. The coach accepts, swaps dates, asks questions, and manages the season in one place.

**The example used throughout:**

> "Hey, can my team get Tuesdays and Thursdays 6 to 8pm, Jan 12 through Mar 25? Full court, about 12 guys. What would that cost, and do we need insurance?"

FrontDesk finds 22 sessions and 44 hours, with 3 sessions already taken. It suggests a swap for each, prices the season at $3,080 at $70 an hour, takes off the gym's 10% long-season discount for a total of **$2,772**, quotes the gym's insurance rule, and drafts the reply.

## 2. Problem

Booking one hour is easy to put online. Booking a season is not. A season request has many dates, conflicts, swaps, a custom total, policy questions, and changes later on. Someone at the gym works through all of it by hand.

**Research: 106 places that rent courts, in 25 states.** 71 of them show clearly how booking works.

| How you book | Private gyms | City, college, nonprofit, church | Total |
|---|---|---|---|
| A person confirms | 10 | 42 | 52 |
| Instant online | 12 | 2 | 14 |
| Both | 2 | 3 | 5 |

- **57 of 71 (80%)** have a person handle some or all bookings
- **12 of 24 private gyms** offer instant booking only, so single-hour booking is already well served
- **Season rentals are handled separately even where online booking exists.** Peak Sports Academy and Hillsboro Futsal book single sessions online and take long-term rentals by email or a separate form.

*Collected December 18 to 19, 2026 from public web pages. It is not a random sample. The dataset lists every place with its source.*

## 3. Users

| User | Wants |
|---|---|
| **Gym owner or manager** | Say yes to good bookings in seconds, from a phone, without mistakes |
| **Front desk staff** | Prepare replies and answer questions without changing prices |
| **Renter:** coach, trainer, league, family, or pickup group | A fast answer, a clear price, and an easy way to change dates |

This document says "coach" for anyone who rents.

## 4. Goals

- **G1:** Turn a season request into a ready-to-approve quote in under 20 seconds
- **G2:** Let an owner review and approve a clear request in under 30 seconds
- **G3:** Show only correct dates, conflicts, and prices
- **G4:** Answer policy questions from the gym's own documents, with the source shown
- **G5:** Let coaches accept, swap, ask, and manage a season without calling the gym
- **G6:** Work as a gym's whole booking system, or alongside the one it already has

## 5. Two ways to use it

| | Full mode | Connected mode |
|---|---|---|
| **For** | Gyms using forms, email, phone, or a spreadsheet | Gyms that already have a calendar or online booking |
| **Calendar** | FrontDesk is the calendar | FrontDesk reads theirs |
| **Single sessions** | Booked in FrontDesk | Stay in their current system |
| **Season rentals** | FrontDesk | FrontDesk |
| **After approval** | Booked right away | Added to their calendar if the connection allows it. If not, the owner gets a checklist and confirms when done. |
| **Double booking** | Prevented by FrontDesk | Their calendar is checked again at approval and at acceptance |

Both modes share the same quotes, rules, pricing, and coach pages.

## 6. How it works

1. **A request arrives** by web form, or the owner pastes a message from anywhere
2. **AI reads it** and fills in days, times, dates, court size, group size, and any questions
3. **Code checks it.** Missing or impossible details are flagged.
4. **Code builds the schedule:** every date, every conflict, and a swap for each
5. **Code prices it** using the owner's current rates, discounts, and fees
6. **Rules search finds the policies** that answer the coach's questions
7. **AI writes the reply** from those results, with a source for every policy
8. **Code checks the reply** against the schedule, price, and sources
9. **The owner decides:** approve, edit, reject, or ask for a change in plain words
10. **The court time is held** and the coach gets a private page
11. **The coach accepts, swaps dates, or asks a question.** Anything that changes the deal goes back to the owner.
12. **The season runs.** The coach can request changes, and everyone sees the same schedule and balance.

## 7. How pricing works

**The owner sets the rules. Code does the math. Nothing is hardcoded.**

Owners can change these at any time, with no developer:
- **Rates** by court size, day, and time, such as $70 on weekdays and $90 on weekends
- **Discounts** by number of sessions, group type, or date range, such as 10% off for 20 or more sessions
- **Fees** such as cleaning, a scoreboard, or extra staff
- **Limits** such as a 1 hour minimum
- **Who can rent,** with different rates, limits, and policies for each type if they want
- **Payment terms:** deposit, monthly, all at once, or pay at the gym

**Example**

| Step | Amount |
|---|---|
| 22 sessions x 2 hours | 44 hours |
| 44 hours x $70 weekday rate | $3,080 |
| 10% off for 20 or more sessions | -$308 |
| **Total** | **$2,772** |

- If the owner changes the rate to $80, the next quote uses $80. Quotes already sent keep their price until they expire.
- If two discounts apply, the larger one is used unless the owner allows both
- AI never sets, changes, or suggests a price. If a coach asks for a better deal, FrontDesk checks whether a rule covers it. If not, the owner decides.
- The owner can override the total on one quote. The change and the reason are saved.

**Why code and not AI:** the same request and the same rules must always give the same total, and the owner must be able to see how it was worked out.

## 8. User stories

**US1. Review a request.** As an owner, I want the schedule, conflicts, and price on one screen.
- Conflicts and swaps come first
- The price shows each rate, discount, and fee
- Every policy opens the exact passage it came from

**US2. Stay in control.** As an owner, I want nothing sent, held, or booked without my approval.
- Approving twice has the same effect as approving once
- Staff can prepare quotes but cannot approve them

**US3. Change a quote in plain words.** As an owner, I want to type "move the conflicts to Fridays" and get a new version.
- The new version passes the same checks and still needs approval
- If part of it cannot be done, it says which part

**US4. Unclear requests.** As an owner, I want problems named, not guessed at.
- The reason is in plain words, such as "No end date given"
- The draft asks the coach only for what is missing

**US5. Accept.** As a coach, I want to confirm the whole season with one tap.
- Every session is booked together, or none are
- An expired quote explains what to do next

**US6. Swap dates.** As a coach, I want to move sessions on a calendar and see the price update.
- Only open times can be picked
- The new price uses the same rules
- The change goes to the owner. My original dates stay held until the owner answers or the hold ends.

**US7. Ask or negotiate.** As a coach, I want to write back and get an answer.
- The whole conversation stays with the quote
- AI drafts each answer, and the owner approves it

**US8. Manage the season.** As a coach, I want to cancel a day, add a game, and see what I owe.
- The gym's cancellation rules are applied and shown before I confirm
- The owner approves changes, and the balance updates

**US9. Set up the gym.** As an owner, I want to enter courts, hours, rates, discounts, fees, and policies myself.
- A sample request shows what a quote would look like before going live

**US10. Connect my calendar.** As an owner with a booking system, I want FrontDesk to respect what is already booked.
- I can see when it last synced
- If the connection fails, FrontDesk stops approving until I check or reconnect

**US11. Choose between requests.** As an owner, I want to see when two requests want the same time, and pick.
- Both requests show side by side with sessions, total, date received, and whether they have rented before
- FrontDesk does not pick or rank them
- When I approve one, the other gets a new draft with swaps for the times it lost

**US12. Choose who can rent.** As an owner, I want to decide which kinds of rentals I take.
- Everyone is allowed until I turn a type off
- A request for a type I do not take gets a polite draft that says so

**US13. Bring my old data.** As an owner, I want to load my customers and bookings from a spreadsheet.
- I see how many rows were added, already there, and set aside
- Each row set aside says what is wrong with it

**US14. See how it is going.** As an owner, I want one page with my numbers.
- Each number says what it counts and over what dates
- Made-up demo data is labeled as made up

## 9. Functional requirements

Numbers stay fixed so the design document keeps matching.

### Requests
- **FR1:** Accept a request by form or pasted text, up to 2,000 characters
- **FR2:** Pull out sport, weekdays, times, date range, court size, group size, flexibility, and questions
- **FR3:** Mark each detail as stated, assumed, or missing. Never fill a missing date, time, or court size silently.
- **FR4:** Let the owner correct any detail and rebuild the quote
- **FR53:** Identify the rental type (team, league, training, party, pickup, other) and apply that gym's rules for it
- **FR54:** Flag open requests that overlap, show them side by side, and rebuild the others when one is approved

### Schedule
- **FR5:** Turn a repeating request into exact sessions in the gym's local time, including across daylight saving changes
- **FR6:** Find conflicts with bookings, holds, closures, opening hours, and connected calendars
- **FR7:** Treat a full court as both halves, so full and half court bookings block each other
- **FR8:** Suggest swaps in this order: same time on another court, closest time that day within 90 minutes, same time another day that week. If none exist, say so.

### Pricing
- **FR9:** Calculate every price from the owner's current rates, discounts, fees, and limits
- **FR10:** If a rate is missing, send it to the owner
- **FR36:** Let owners create, change, and turn off rates, discounts, and fees, with a preview
- **FR37:** Keep the rules used for each quote, so an old total can always be explained
- **FR38:** Let the owner override one quote's total, with a reason
- **FR55:** Let each gym set its payment terms, by rental type if needed, and show amounts and due dates on every quote

### Rules search (RAG)
- **FR25:** Owner can add, replace, and archive policy documents (Markdown or text PDF, up to 5 MB)
- **FR26:** Search by meaning and by keyword, combine the results, then rerank them
- **FR27:** Search only that gym's current documents
- **FR28:** Show the document, section, and exact quote for every policy used
- **FR29:** When the documents do not answer a question, send it to the owner

### Reply and approval
- **FR11:** Draft replies using only the schedule, price, and policies found
- **FR12:** Block any draft with a wrong date, time, or price, or a policy quote that is not in its source
- **FR13:** Owner can approve, edit, or reject. Edits are checked again.
- **FR14:** Approving holds every session for 48 hours. The owner can change the length. If a time was taken, approval stops and shows it.
- **FR16:** Send to the owner: price requests outside the rules, contracts, refunds, complaints, groups over capacity, and anything outside court rental
- **FR30:** Let owners ask for changes in plain words. An agent looks up openings, prices, and policies to build the new version.
- **FR31:** The agent stops after 6 lookups or 30 seconds and says what it could not do

### Coach page
- **FR15:** Accept the quote and book every session or none
- **FR39:** Swap sessions on a calendar that shows only open times, with the price updating
- **FR40:** Message the gym on the quote. AI drafts the answer and the owner approves it.
- **FR41:** After booking, request to cancel or add sessions, with the gym's rules applied
- **FR42:** Show the schedule, changes, total, and balance, with a calendar download

### Booking and connections
- **FR43:** Manage a gym's full calendar, including single sessions, closures, and blocked time
- **FR22:** Read a gym's existing calendar through a calendar feed
- **FR44:** Write approved bookings back to Google Calendar, then to other systems that allow it
- **FR45:** Check connected calendars again at approval and acceptance, and show the last sync time
- **FR62:** Send each approved quote to the gym's customer system (CRM) exactly once. Retry a failed send up to 3 times, then let the owner try again.

### Accounts, setup, and records
- **FR17:** Let owners run all setup on their own
- **FR59:** Import old customers and bookings from a CSV file. Loading the same file twice adds nothing.
- **FR60:** Set aside bad and duplicate rows in a review list, with the row number and a plain reason. Good rows still load.
- **FR61:** Show the gym's numbers: requests by status, time to approve, drafts approved without edits, court use, import quality, and AI errors, speed, and cost
- **FR32:** Two roles. Owners do everything. Staff draft but cannot approve or change prices.
- **FR18:** Record every step, decision, time, and AI cost
- **FR24:** Show the AI draft beside the owner's edit

### Live demo
- **FR19:** Give each visitor a private sandbox with made-up data, and no signup
- **FR20:** Create sample dates relative to today
- **FR21:** If the AI limit is reached, samples still work from saved results
- **FR23:** Include two sample venues: a basketball gym and a dance studio
- **FR33:** Publish test results, a comparison of search methods, and failures

### Payments and more ways to reach the gym
- **FR34:** Send and receive real email, including reminders
- **FR35:** Collect payments on the terms the gym chose, and issue refunds the owner approves. Until this is live, FrontDesk shows what is due and the owner marks it paid.
- **FR46:** Coach accounts with all their teams, gyms, and seasons
- **FR47:** A phone app, starting as a website that installs on the home screen
- **FR48:** Text messages: coaches text a request, and approved replies go back by text
- **FR49:** Instagram and Facebook messages from a gym's business account
- **FR50:** Connect an email inbox. Only messages the owner selects or forwards are read.
- **FR51:** AI phone calls that answer questions, take a request, and pass it to the same approval steps
- **FR52:** Several locations under one owner

## 10. Quality requirements

- **NFR1 Correct:** in full mode, two people can never hold or book the same court time. The database enforces this.
- **NFR2 Safe AI:** messages are treated as information, not instructions. The AI cannot send, hold, book, refund, or change prices.
- **NFR3 Private:** collect a name and one contact method. Keep them out of AI requests and logs. Delete requests that never became bookings after 30 days.
- **NFR4 Separate:** one gym can never see another gym's data
- **NFR5 Fast:** 95% of drafts are ready within 20 seconds, and price updates show within 1 second
- **NFR6 First load:** the first page is useful within 3 seconds
- **NFR7 Accessible:** works by keyboard, with a screen reader, and on a small phone
- **NFR8 Low cost:** starts on free plans, with limits on AI use from the first release
- **NFR9 Customer data:** free AI plans are used only with made-up data. Real gyms use a plan that does not train on their data.
- **NFR10 Payments:** card details go only to the payment provider and never touch FrontDesk
- **NFR11 Permission:** texts, calls, and inbox access need clear consent and can be turned off

## 11. Success measures

**Product**

| Measure | Target |
|---|---|
| Time from request to ready draft | Under 20 seconds |
| Time for an owner to review a clear request | Under 30 seconds |
| Drafts approved with no edits | 70% or higher |
| Coach questions answered from the gym's documents | 80% or higher |

**Accuracy, on a published test set:** 60 requests, 40 policy questions, and 20 coach conversations. A person writes or approves every expected answer.

| Measure | Target |
|---|---|
| Request details read correctly | 95% or higher |
| Missing details flagged | 95% or higher |
| Schedules and prices correct, given correct details | 100% |
| Correct policy passage in the top 5 results | 90% or higher |
| Policy quotes that exist in the source | 100% |
| Questions with no answer sent to the owner | 95% or higher |
| Trick messages that caused an unsafe result | 0 |
| AI grader agreement with human grades, on a published sample | Reported, with the cases where they disagree |

The first release starts with 35 cases: 20 requests, 10 policy questions, and 5 trick messages. The set grows to the full size by step 5.

How the test set is built and graded is in `DESIGN.md` section 15. It is a development tool, not part of the product.

## 12. Roadmap

Everything above is in the plan. Each step ends with a working release.

**Core product**

1. **First release.** Any request in plain words becomes a checked schedule, price, and sourced reply that the owner approves, edits, or rejects. Also: data import, the Numbers page, CRM sync, and published AI test results.
2. **Setup and any price rule.** Owner setup screens, rental types, fees, and payment terms
3. **Policy management.** Policy uploads, reranking, and the full search comparison
4. **Safe booking.** Holds, overlapping requests, coach page, accept, swap dates, and roles
5. **The whole season.** Coach messages, changes in plain words, cancel and add sessions, balances
6. **Connected mode.** Calendar feeds, Google Calendar, second venue, full public test results, then a full design upgrade

**Growing it**

7. **Real email.** Comes first because every gym and coach already uses it
8. **Payments.** Test mode, then deposits and payment plans
9. **Coach accounts and phone app**
10. **Text messages**
11. **Social messages and connected inbox**
12. **AI phone calls.** Last, because it depends on everything before it working well

## 13. Risks and how the product handles them

| Risk | Response |
|---|---|
| Connected calendar is out of date | Check again at approval and acceptance. Stop if it cannot be reached. |
| AI misreads a request | Details are shown for correction, and uncertain ones are flagged |
| Policies change | Only current versions are searched |
| Old data is messy | Bad rows are set aside with a reason, and never block the good ones |
| The CRM is down | The approval still counts, and the sync retries without sending twice |
| Coaches swap dates over and over | One open change at a time per quote |
| Owners approve without reading | Conflicts, swaps, and overrides are highlighted |
| Text and call rules differ by place | Consent is recorded, and each channel launches only after its rules are checked |

## 14. Defaults

- Holds last 48 hours
- Swaps try the same day first
- Every change to a quote needs a new approval
- Anyone can send a request
- The owner picks between requests for the same time
- Each gym must choose its payment terms during setup. The sample gym uses a deposit.
- Owners can change holds, swaps, and who can rent in setup. Approval is always required.
- The name is FrontDesk

## 15. Approval

- [ ] Ariya approves this PRD
