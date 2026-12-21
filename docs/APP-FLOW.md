# FrontDesk App Flow

**Status:** Draft 1, waiting for Ariya's approval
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
| Inbox | `/inbox` | Owner, staff, demo visitor | 2 |
| New request | `/new` | Renter, owner, staff | 2 |
| Setup | `/setup` | Owner | 2, policies in 3, calendars in 6 |
| How it works | `/runs/{id}` | Owner, staff, demo visitor | 2 |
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
  R -->|How it works| H[How it works]
  R -->|Approve sends a link| C[Coach page]
  C -->|Swap, question, or change| I
```

## 3. Rules for every screen

- **Loading:** say what is happening. Under half a second, show nothing.
- **Error:** what happened, what to do next, and a button to do it
- **Typed text is never lost** when something fails
- **Back** always goes where you came from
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
| Loading after "Try it" | "Copying the sample gym," then "Checking 22 dates" |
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
5. **Reply:** the message the coach would get
6. **All sessions:** closed at first, opens to the full list
7. **Approve bar:** total and "Approve quote"

| State | What happens |
|---|---|
| No conflicts | Part 3 is gone, and the answer says "All 22 sessions are open." |
| No swap for a session | It is first in part 3: "No open time that week." It is left out of the price. |
| Approving | The button says "Approving..." and a second tap does nothing |
| Approved | "Approved. This is a demo, so nothing was sent." The button becomes "Start over." |
| Already approved, page reloaded | Shows the approved version |
| Approve fails | "We could not approve this. Nothing changed." with "Try again" |
| Demo expired | "This demo has reset." with "Start a new one" |

**Not in step 1:** edit, reject, and asking for changes. Those buttons do not appear until they work.

## 5. Later journeys

### A real request (step 2, US1, US4, US9, US12)

1. A renter fills in **New request**, or the owner pastes a message there
2. The renter sees "Got it. The gym will reply to you." The owner goes to the **Inbox**.
3. The inbox has three groups: **Needs you**, **Ready**, **Done**
4. Tapping one opens **Request**. If something is missing, that shows first, with the field to fix it.
5. Fixing a field rebuilds the schedule and price on the same page
6. The owner approves, edits, or rejects. Rejecting asks for a reason and drafts a polite reply.

| State | What happens |
|---|---|
| Empty inbox | "No requests yet." with "Copy your form link" and "Paste a message" |
| AI is down | Schedule and price still show, with a basic reply: "Check this one closely." |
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

- [ ] Ariya approves the step 1 flow
