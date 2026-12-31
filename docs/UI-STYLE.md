# FrontDesk UI Style

**Status:** Draft 2. Ariya chose "clean and calm," built in two stages, on December 19, 2026.

**Rule:** no color, font, size, or component goes in the app unless this file allows it for the current stage. If something is missing, ask, then add it here first.

## Two stages

**Stage 1, now through roadmap step 6: template.** Get it working first.
- Use plain shadcn/ui components as they come. They are placeholders.
- Only swap in the colors from section 2 and the fonts from section 3, set once in one theme file. The same file also sets control heights, so buttons and inputs meet the 48 tall rule in section 9.
- No custom components, animations, or extra polish. A plain list stands in for the season strip.
- Still required: section 9 (access checks), clear labels, and every state in `APP-FLOW.md`
- Keep looks apart from logic. Prices, dates, and data loading never live inside a visual component, so stage 2 can replace the looks safely.

**Stage 2, at the end of roadmap step 6: Ariya's own UI.** Ariya designs it, with AI helping, and replaces the template one screen at a time, starting with the landing page and the request page.
- The new design goes in this file first, then into the app
- Sections 1 to 8 are a starting point for that, not a requirement
- Section 9 and the states in `APP-FLOW.md` still apply, so nothing that works gets lost

---

## 1. The idea

A gym owner is standing in a loud gym, reading on a phone, with one hand free. The screen should answer one question fast: **can I say yes to this?**

- Calm surface, strong text, one accent color
- Color means something. It is never decoration.
- The schedule is the star, so it gets the space

## 2. Colors

| Name | Hex | Use |
|---|---|---|
| `page` | `#F6F8F7` | Page background |
| `surface` | `#FFFFFF` | Panels, inputs, the approve bar |
| `ink` | `#16211D` | Main text |
| `muted` | `#55635D` | Labels and supporting text |
| `line` | `#DCE3E0` | Dividers between rows |
| `control` | `#7C8A84` | Borders of inputs and secondary buttons |
| `accent` | `#0B6B4F` | Main button, links, focus ring, success |
| `accent-dark` | `#085440` | Main button when hovered or pressed |
| `accent-tint` | `#E3F1EB` | Success message, selected row |
| `warn` | `#C77700` | Conflict marks and icons only, never text |
| `warn-text` | `#7A4A00` | Conflict text |
| `warn-tint` | `#FDF0D5` | Conflict row background |
| `error` | `#A3241B` | Errors and destructive actions |
| `error-tint` | `#FBE9E7` | Error message background |

**What the colors mean**

| Meaning | Look |
|---|---|
| Open session | Plain. No color, because most sessions are fine. |
| Conflict with a swap | Amber, with the word "Moved" |
| Conflict with no swap | Red, with the words "No open time" |
| Approved | Green, with the word "Approved" |

Color never works alone. A word or shape always says the same thing.

**Light mode only.** Dark mode waits until after roadmap step 6.

## 3. Type

| Font | Use | Why |
|---|---|---|
| **Barlow Semi Condensed**, 600 | Page titles, totals, section headings | Looks like gym signs and jersey lettering, and fits long text on a phone |
| **Public Sans**, 400 and 600 | Everything else | Plain and easy to read at small sizes |

Both are free, and are served from our own site instead of Google.

| Style | Size / line | Font |
|---|---|---|
| Total price | 40 / 44 | Barlow 600 |
| Page title | 32 / 36 | Barlow 600 |
| Section heading | 22 / 28 | Barlow 600 |
| Body, buttons, inputs | 16 / 24 | Public Sans 400, buttons 600 |
| Labels and details | 14 / 20 | Public Sans 400 |

- Nothing smaller than 14
- Dates, times, and prices use `font-variant-numeric: tabular-nums`, so they line up in columns
- Text lines stop at about 65 characters
- Sentence case everywhere. No all caps.

## 4. Spacing and layout

- **Spacing steps:** 4, 8, 12, 16, 24, 32, 48, 64. Nothing in between.
- **Page edge:** 16 on a phone, 32 on a computer
- **Width:** content stops at 1120
- **Phone first:** one column. From 900 wide, the request page is two columns: schedule on the left, price and reply on the right.
- **Left aligned.** Nothing is centered except the content of an empty state.
- **Corners:** 6 on buttons, inputs, and panels. No pills.
- **Shadow:** only on things that float, such as the approve bar and dialogs: `0 2px 12px rgba(22, 33, 29, 0.12)`

## 5. The season strip

This is the one thing people should remember about FrontDesk. It shows a whole season at a glance.

- One column per week, one row per day booked
- Each session is a 16 by 16 square
- Open is an `ink` outline. Moved is filled `warn`. No open time is filled `error` with a line through it. Approved is filled `accent`.
- A short label under the first week of each month
- It sits above the schedule on the request page, the landing page, and the coach page
- It is a picture of the list below it. Screen readers get one sentence instead, such as "22 sessions, 3 moved."
- More than 14 weeks on a phone wraps to a second line. It never scrolls sideways.

## 6. Components

**Buttons**
- **Main:** `accent` background, white text, 48 tall. One per screen.
- **Secondary:** `surface` background, `control` border, `ink` text
- **Destructive:** `surface` background, `error` border and text
- The label says what happens: "Approve quote," not "Submit"
- While working: the label changes to "Approving..." and a second tap does nothing
- Focus: 2 wide `accent` ring with a 2 gap

**Approve bar:** on a phone it stays at the bottom with the total on the left and the main button on the right

**Rows, not cards:** lists use a `line` divider between rows, at least 56 tall. Do not put every item in its own box.

**Panels:** `surface` background, `line` border, 16 padding. Used for the price and the reply. Never a panel inside a panel.

**Forms**
- Label above the input, always visible. Never only a placeholder.
- Inputs are 48 tall with a `control` border
- Errors sit under the input in `error`, and say how to fix it

**Navigation:** logo text on the left, then up to 4 text links. On a phone, the signed-in app uses a bottom bar with icons and labels.

**Messages:** tinted background, one sentence, and one action if there is one. They stay until closed if they need a decision.

**Policy sources:** the quoted words, then the document and section as a link. Tapping opens the full passage.

**Loading:** show the real steps, such as "Checking 22 dates." No fake progress bar. Under half a second, show nothing.

**Motion:** 150 milliseconds, only to show a change. Off when the device asks for less motion.

**Icons:** Lucide, 20 wide, and always beside a word

## 7. Words

- Short and plain, the way a good front desk person talks
- Say "you" and "we could not," never "user" or "invalid input"
- An error says what happened and what to do next
- The AI is never a character. No name, no "I'm thinking," no sparkles.

## 8. Never

- Gradients, glass effects, glowing edges, or background blobs
- Purple or blue-violet accents
- Emoji as icons
- Three matching feature cards in a row
- A tinted pill on every label
- Everything centered
- Made-up reviews, customer logos, or statistics

## 9. Access checks

- Text contrast is at least 4.5 to 1, and marks and input borders at least 3 to 1. Every pair above was checked.
- Anything you can tap is at least 48 by 48 on a phone. Season strip squares are not tappable.
- Everything works by keyboard, in a sensible order, with a visible focus ring
- The page still works at 200% zoom and at 320 wide

## 10. Still to decide

| Question | By |
|---|---|
| Any sites or apps Ariya wants it to feel like? | Before task 1.12, optional |
| Logo, or just the name in Barlow? | Before task 1.12. The name is fine to start. |

## 11. Approval

- [ ] Ariya approves this style
