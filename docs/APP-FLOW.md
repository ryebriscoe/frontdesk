# FrontDesk App Flow

**Status:** Draft 2 (December 30, 2026). The first release has more screens: inbox, new request, import, How it works, and Numbers.
**Builds:** `PRD.md` user stories (US) and `DESIGN.md` section 12. Looks come from `UI-STYLE.md`.

**Rule:** no new screen, button, or step unless it is here first.

**Season strip:** it arrives with the UI upgrade at the end of roadmap step 6. Until then, show the plain session list wherever this file says season strip.

Step 1 is written in full. Later journeys are mapped so the screens connect, and get their details right before they are built.

---

## 1. Every screen

| Screen | Address | Who | Roadmap step |
|---|---|---|---|
| Landing | `/` | Anyone | 1 |
| Request | `/requests/{id}` | Owner, staff, demo visitor | 1 |
| Inbox | `/inbox` | Owner, staff, demo visitor | 1 |
| New request | `/new` | Demo visitor in 1. Renter, owner, and staff from 2. | 1 |
| How it works | `/runs/{id}` | Owner, staff, demo visitor | 1 |
| Import | `/import` | Owner, demo visitor | 1 |
| Numbers | `/numbers` | Owner, staff, demo visitor | 1 |
| Setup | `/setup` | Owner | 2, policies in 3, calendars in 6 |
| Results | `/results` | Anyone | 3, full version in 6 |
| Coach page | `/accept/{token}` | Anyone with the link | 4 |
| Sign in | `/sign-in` | Owner, staff | 4 |

## 2. How they connect

```mermaid
flowchart TD
  L[Landing] -->|Try it| R[Request]
  L --> RS[Results]
  N[New request] --> I[Inbox]
  S[Sign in] --> I
  I -->|Tap a request| R
  I --> SE[Setup]
  I --> IM[Import]
  I --> NU[Numbers]
  R -->|Back to inbox| I
  R -->|How it works| H[How it works]
  R -->|Approve sends a link| C[Coach page]
  C -->|Swap, question, or change| I
```

**Menu, from step 1:** Inbox, New request, Import, Numbers. It appears after "Try it," not on the landing page.

## 3. Rules for every screen

- **Loading:** say what is happening. Under half a second, show nothing.
- **Error:** what happened, what to do next, and a button to do it
- **Typed text is never lost** when something fails
- **Back** always goes where you came from
- **Demo label:** every screen after the landing page says "Demo. All data is made up."
- **Not allowed or not found** look the same: "We could not find that page." This does not reveal that another gym's page exists.

## 4. Step 1: try the demo

**Goal:** a stranger approves a quote within 60 seconds (US1, US2)

```mermaid
flowchart TD
  A[Landing shows the coach's message] --> B{Tap Try it}
  B --> C[Copy the sample gym and build the quote]
  C -->|Worked| D[Request page]
  C -->|Too many tries| E[Wait message with a time]
  C -->|Server problem| F[Message with Try again]
  F --> B
  D --> G{Tap Approve quote}
  G -->|Worked| H[Approved message]
  G -->|Server problem| I[Still here, try again]
  I --> G
  H --> J{Start over}
  J --> C
```

### Landing

| Part | What it shows |
|---|---|
| Top | The coach's message, exactly as written, then the season strip it turns into |
| Main button | "Try it" |
| Below | Three plain sentences: checks every date, works out the price, you approve |

| State | What happens |
|---|---|
| Loading after "Try it" | "Copying the sample gym," then "Checking 22 dates." The sample's AI answer is a saved one, so it is quick and always works. The page says "Saved AI answer." |
| Server waking up, over 5 seconds | "Waking up the demo. This can take up to a minute." |
| Too many tries | "You have started a lot of demos. Try again at 3:40." |
| Server problem | "We could not start the demo. Your internet is fine, this is on us." with "Try again" |
| Already has a demo | The button says "Continue your demo," with "Start over" beside it |

### Request

From top to bottom on a phone:

1. **The answer:** "22 sessions. 19 open, 3 moved."
2. **Season strip**
3. **The 3 moved sessions:** the date asked for, why it is taken, and the new time
4. **Price:** each step, then the total
5. **Reply:** the message the coach would get, with a link on each rule that opens the exact policy words. It says where the draft came from: "AI draft," "Saved AI answer," or "Basic reply." A link opens **How it works**.
6. **All sessions:** closed at first, opens to the full list
7. **Approve bar:** total, "Approve quote," "Edit reply," and "Reject"

| State | What happens |
|---|---|
| No conflicts | Part 3 is gone, and the answer says "All 22 sessions are open." |
| No swap for a session | It is first in part 3: "No open time that week." It is left out of the price. |
| Approving | The button says "Approving..." and a second tap does nothing |
| Approved | "Approved. This is a demo, so nothing was sent." The button becomes "Start over." |
| Already approved, page reloaded | Shows the approved version |
| Approve fails | "We could not approve this. Nothing changed." with "Try again" |
| Something is missing | It shows first: "No end date given," with a field to fill in. Saving rebuilds the schedule and price. |
| A question no policy answers | "Your policies do not answer this:" with the question. The owner can add an answer with "Edit reply." |
| Editing the reply | The text opens with "Save" and "Cancel." The first draft stays below it as "First draft." |
| Edit has a wrong date, time, or price | "This does not match the quote:" with the part that is wrong. It cannot be approved until fixed. |
| Rejecting | Asks for a reason, then moves it to Done. Nothing is sent. |
| AI is down or its daily limit is reached | The schedule and price still show, with a basic reply: "The AI is not available. Check this one closely." |
| Approved, CRM sync worked | "Copied to the practice CRM. Nothing left FrontDesk." |
| Approved, CRM sync failed 3 times | "Approved, but we could not copy it to the CRM." with "Try again" |
| Demo expired | "This demo has reset." with "Start a new one" |

**Not in step 1:** asking for changes in plain words. That button does not appear until it works.

### New request

1. A box for the message, up to 2,000 characters, and three examples to tap: a season, a one-time party, and one with details missing
2. "From" shows a made-up customer. It cannot be changed in the demo, so nobody types real contact details.
3. "Send request" opens **Request** while the AI works

| State | What happens |
|---|---|
| Working | "Reading the message," then "Checking dates," then "Writing the reply" |
| Empty or too long | Says so beside the box, and keeps the text |
| Not about renting a court | It goes to **Needs you** with "This does not look like a rental request." |

### Inbox

Three groups: **Needs you**, **Ready**, **Done**. Each row shows the customer, the dates asked for, the total, and why it needs the owner. Tapping one opens **Request**.

| State | What happens |
|---|---|
| Nothing in a group | "Nothing here." |

### Import

1. Two buttons in the live demo: "Load messy customers" and "Load messy bookings." On a computer running FrontDesk locally, a file can also be picked.
2. The result: "42 rows. 31 added, 4 already here, 7 set aside." (Example. Use the real counts.)
3. Below it, the review list: row number, what is wrong in plain words, and the row as it arrived

| State | What happens |
|---|---|
| Same file again | "Nothing new. Every good row was already here." |
| Wrong columns | "This file is missing a column: phone." Nothing is loaded. |
| File too big | "Files can be up to 1 MB and 2,000 rows." |

### How it works

Each step from top to bottom: what it did, what came back, how long it took, and its cost. The top line has the total time, cost, model, and prompt version. The sample request shows its recorded run, labeled "Recorded earlier." A stopped run shows where and why.

### Numbers

1. **Requests:** by day and where they are now
2. **Replies:** median time to approve, and drafts approved without edits
3. **Court use:** booked time against open time, for each court
4. **AI:** runs, basic replies used, failures, typical speed, and cost
5. **Imports:** rows added, already here, and set aside

Every number has one line that says what it counts. The page covers the last 60 days. The top says "The gym's history is made up. AI numbers are real runs from this demo."

| State | What happens |
|---|---|
| No AI runs yet | "No AI runs yet." with "Write a request" |

## 5. Later journeys

### A real renter's request (step 2, US1, US4, US9, US12)

This adds a public form with contact details, and rental types, to the step 1 screens.

1. A renter fills in **New request**, or the owner pastes a message there
2. The renter sees "Got it. The gym will reply to you." The owner goes to the **Inbox**.
3. From there it works as in step 1. Rejecting now drafts a polite reply.

| State | What happens |
|---|---|
| Empty inbox | "No requests yet." with "Copy your form link" and "Paste a message" |
| Rental type is turned off | The draft says so politely |
| No rates set up | Goes to **Setup**, and comes back after |

### Accept a quote (step 4, US5)

1. The coach opens the link and sees the season strip, sessions, total, what is due and when, and how long the hold lasts
2. "Accept all 22 sessions" books them all
3. They see a confirmation and can add it to their calendar

| State | What happens |
|---|---|
| Opened again after accepting | The same confirmation |
| Hold ended | "This hold ended Tuesday at 6pm." with "Ask the gym to renew" |
| Bad link | "This link does not work. Ask the gym for a new one." |

### Swap dates (step 4, US6)

1. The coach taps "Change dates," then a session
2. Only open times can be picked. The total updates each time.
3. "Send changes to the gym" puts it in the owner's inbox
4. The coach sees "Waiting for the gym. Your original dates are still held."
5. The owner approves or declines, and the coach page updates

If someone else takes a time first: "That time was just taken. Pick another." Other picks are kept.

### Two requests for the same time (step 4, US11)

1. Both show "Overlaps with another request" in the inbox
2. Tapping it shows them side by side: sessions, total, date received, and whether they have rented before
3. The owner approves one. The other gets a new draft with swaps and moves to **Needs you**.

### Questions (step 5, US7)

1. The coach writes on the coach page
2. The owner sees the question with a drafted answer and its policy source
3. The owner approves or edits it, and it appears on the coach page

No policy covers it: there is no draft. The owner sees "Your policies do not answer this" and writes it.

### Ask for a change in plain words (step 5, US3)

1. On **Request**, the owner types "move the conflicts to Fridays"
2. A new version appears with the changes marked
3. The owner approves it or goes back to the old one

If only part works, it says which part and why.

### Manage the season (step 5, US8)

1. After booking, the coach page shows upcoming sessions, changes, and the balance
2. "Cancel this day" shows the gym's rule and the credit before anything is sent
3. The owner approves, and the balance updates

### Connect a calendar (step 6, US10)

1. The owner adds a calendar in **Setup** and sees a preview of busy times
2. Every page that depends on it shows "Checked 2 minutes ago"
3. If it cannot be reached, "Approve" explains why it is stopped and offers "Check again"

## 6. Still to decide

| Question | By | Suggested answer |
|---|---|---|
| How do owners and staff sign in? | Step 4 | See `DESIGN.md` section 18 |
| Can a coach send one message while a date change is waiting? | Step 5 | Yes. Only date changes are limited to one at a time. |

## 7. Approval

- [ ] Ariya approves the step 1 flow (Draft 2)
