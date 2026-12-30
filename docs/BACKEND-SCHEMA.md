# FrontDesk Backend Schema

**Status:** Draft 2 (December 30, 2026). Covers the bigger roadmap step 1: adds customers, imports, policies, AI runs, the outbox, and the Numbers views. No migration has been written yet, so step 1 tables were changed in place.
**Builds:** `DESIGN.md` sections 6, 8, 9, and 10

**Rule:** no table or column goes in the code unless it is here first. Change this file, get approval, then write the migration.

The tables for each later step are added here right before that step is built.

---

## 1. Rules for every table

- **IDs** are UUIDs. Random IDs cannot be guessed in a link.
- **Money** is whole cents in an `integer`. Never a decimal. One exception: AI cost is in millionths of a dollar (`cost_microusd`), because one call costs less than a cent.
- **Moments** are `timestamptz` in UTC. Session times are a `tstzrange` that includes the start and excludes the end.
- **Weekly hours and rates** use the gym's local time, stored as minutes after midnight. 6pm is 1080.
- **Weekdays:** 0 is Monday, 6 is Sunday, the same as Python
- **Every table with gym data has `venue_id`.** Links between tables include it, so a row can never point at another gym's data.

## 2. How the tables connect

```mermaid
erDiagram
  venues ||--o| demo_sessions : "belongs to a visitor"
  venues ||--o{ units : has
  venues ||--o{ spaces : has
  spaces ||--o{ space_units : uses
  units ||--o{ space_units : "is part of"
  venues ||--o{ opening_hours : has
  venues ||--o{ closures : has
  spaces ||--o{ rates : "is priced by"
  venues ||--o{ discounts : has
  spaces ||--o{ reservations : "is booked by"
  reservations ||--o{ reservation_units : takes
  units ||--o{ reservation_units : "is taken by"
  venues ||--o{ requests : receives
  requests ||--o{ quotes : "gets versions"
  quotes ||--o{ quote_sessions : lists
  quotes ||--|| price_snapshots : "explains price"
  quotes ||--o| approvals : "approved by"
  venues ||--o{ requesters : knows
  requesters ||--o{ requests : sends
  requesters ||--o{ reservations : "is booked for"
  venues ||--o{ import_batches : loads
  import_batches ||--o{ import_issues : "sets aside"
  venues ||--o{ documents : has
  documents ||--o{ passages : "is split into"
  quotes ||--o{ quote_sources : cites
  passages ||--o{ quote_sources : "is quoted by"
  requests ||--o{ runs : "is worked on by"
  runs ||--o{ run_steps : records
  quotes ||--o| outbox : "is synced by"
```

`rate_limits` stands alone. It holds no gym data.

## 3. Tables for step 1

### The gym

```sql
CREATE EXTENSION IF NOT EXISTS btree_gist;
-- The vector extension is created once with the database users (section 4), not here.

-- One row per gym. Each demo visitor gets their own copy of the sample gym.
CREATE TABLE venues (
  id                       uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  name                     text NOT NULL,
  time_zone                text NOT NULL,               -- such as America/Los_Angeles
  is_template              boolean NOT NULL DEFAULT false,
  allow_discount_stacking  boolean NOT NULL DEFAULT false,
  created_at               timestamptz NOT NULL DEFAULT now()
);

-- The smallest pieces that can be booked, such as half A and half B.
CREATE TABLE units (
  id        uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  venue_id  uuid NOT NULL REFERENCES venues ON DELETE CASCADE,
  name      text NOT NULL,
  UNIQUE (venue_id, id),
  UNIQUE (venue_id, name)
);

-- What people rent, such as full court or half court A.
CREATE TABLE spaces (
  id         uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  venue_id   uuid NOT NULL REFERENCES venues ON DELETE CASCADE,
  name       text NOT NULL,
  court_size text NOT NULL CHECK (court_size IN ('full', 'half')),
  is_active  boolean NOT NULL DEFAULT true,
  UNIQUE (venue_id, id),
  UNIQUE (venue_id, name)
);

-- Full court uses both halves, so it has two rows here.
CREATE TABLE space_units (
  venue_id  uuid NOT NULL,
  space_id  uuid NOT NULL,
  unit_id   uuid NOT NULL,
  PRIMARY KEY (space_id, unit_id),
  FOREIGN KEY (venue_id, space_id) REFERENCES spaces (venue_id, id) ON DELETE CASCADE,
  FOREIGN KEY (venue_id, unit_id)  REFERENCES units  (venue_id, id) ON DELETE CASCADE
);

CREATE TABLE opening_hours (
  id            uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  venue_id      uuid NOT NULL REFERENCES venues ON DELETE CASCADE,
  weekday       smallint NOT NULL CHECK (weekday BETWEEN 0 AND 6),
  start_minute  integer NOT NULL CHECK (start_minute >= 0),
  end_minute    integer NOT NULL CHECK (end_minute <= 1440),
  CHECK (end_minute > start_minute),
  EXCLUDE USING gist (venue_id WITH =, weekday WITH =,
                      int4range(start_minute, end_minute) WITH &&)
);

-- No unit means the whole gym is closed.
CREATE TABLE closures (
  id        uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  venue_id  uuid NOT NULL REFERENCES venues ON DELETE CASCADE,
  unit_id   uuid,
  during    tstzrange NOT NULL CHECK (NOT isempty(during)),
  reason    text NOT NULL,
  FOREIGN KEY (venue_id, unit_id) REFERENCES units (venue_id, id) ON DELETE CASCADE
);
```

### The owner's price rules

```sql
-- The database refuses two rates for the same space and time.
CREATE TABLE rates (
  id              uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  venue_id        uuid NOT NULL,
  space_id        uuid NOT NULL,
  weekday         smallint NOT NULL CHECK (weekday BETWEEN 0 AND 6),
  start_minute    integer NOT NULL CHECK (start_minute >= 0),
  end_minute      integer NOT NULL CHECK (end_minute <= 1440),
  cents_per_hour  integer NOT NULL CHECK (cents_per_hour >= 0),
  CHECK (end_minute > start_minute),
  FOREIGN KEY (venue_id, space_id) REFERENCES spaces (venue_id, id) ON DELETE CASCADE,
  EXCLUDE USING gist (space_id WITH =, weekday WITH =,
                      int4range(start_minute, end_minute) WITH &&)
);

-- Either a percent or a fixed amount, never both.
CREATE TABLE discounts (
  id            uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  venue_id      uuid NOT NULL REFERENCES venues ON DELETE CASCADE,
  name          text NOT NULL,
  min_sessions  integer NOT NULL DEFAULT 1 CHECK (min_sessions >= 1),
  percent       numeric(5,2) CHECK (percent > 0 AND percent <= 100),
  amount_cents  integer CHECK (amount_cents > 0),
  is_active     boolean NOT NULL DEFAULT true,
  CHECK (num_nonnulls(percent, amount_cents) = 1)
);
```

### Customers

This is the only table for contact details. They can also appear in two places we do not control: a message a coach typed (`requests.message`), and a row set aside by an import (`import_issues.row_data`, kept whole so the owner can fix it). Wherever they are, they never go to the AI or into logs.

```sql
-- One row per customer. The same contact can only appear once per gym.
CREATE TABLE requesters (
  id             uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  venue_id       uuid NOT NULL REFERENCES venues ON DELETE CASCADE,
  name           text NOT NULL,
  contact_type   text NOT NULL CHECK (contact_type IN ('email', 'phone')),
  contact_value  text NOT NULL,                         -- cleaned: lowercase email, or phone digits with country code
  created_at     timestamptz NOT NULL DEFAULT now(),
  UNIQUE (venue_id, id),
  UNIQUE (venue_id, contact_type, contact_value)
);
```

### Bookings

In step 1 this holds only the gym's existing bookings, from the sample gym or an import. Approving a quote does not book anything until step 4. The double booking rule is on from the first day.

```sql
CREATE TABLE reservations (
  id          uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  venue_id    uuid NOT NULL,
  space_id    uuid NOT NULL,
  requester_id  uuid,
  external_ref  text,                                   -- the booking's ID in the gym's old system
  label       text NOT NULL,                            -- such as "Youth league"
  status      text NOT NULL CHECK (status IN ('held', 'booked', 'released')),
  created_at  timestamptz NOT NULL DEFAULT now(),
  UNIQUE (venue_id, id),
  UNIQUE (venue_id, external_ref),                      -- loading the same file twice adds nothing
  FOREIGN KEY (venue_id, space_id) REFERENCES spaces (venue_id, id) ON DELETE CASCADE,
  FOREIGN KEY (venue_id, requester_id) REFERENCES requesters (venue_id, id) DEFERRABLE INITIALLY DEFERRED
);

CREATE TABLE reservation_units (
  id              uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  venue_id        uuid NOT NULL,
  reservation_id  uuid NOT NULL,
  unit_id         uuid NOT NULL,
  during          tstzrange NOT NULL CHECK (NOT isempty(during)),
  active          boolean NOT NULL DEFAULT true,
  FOREIGN KEY (venue_id, reservation_id) REFERENCES reservations (venue_id, id) ON DELETE CASCADE,
  FOREIGN KEY (venue_id, unit_id)        REFERENCES units (venue_id, id) ON DELETE CASCADE,
  CONSTRAINT no_double_booking
    EXCLUDE USING gist (unit_id WITH =, during WITH &&) WHERE (active)
);
```

### Imports

```sql
-- One row per file loaded.
CREATE TABLE import_batches (
  id              uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  venue_id        uuid NOT NULL REFERENCES venues ON DELETE CASCADE,
  kind            text NOT NULL CHECK (kind IN ('customers', 'bookings')),
  file_name       text NOT NULL,
  rows_total      integer NOT NULL CHECK (rows_total >= 0),
  rows_added      integer NOT NULL DEFAULT 0 CHECK (rows_added >= 0),
  rows_unchanged  integer NOT NULL DEFAULT 0 CHECK (rows_unchanged >= 0),   -- already in FrontDesk
  rows_rejected   integer NOT NULL DEFAULT 0 CHECK (rows_rejected >= 0),
  created_at      timestamptz NOT NULL DEFAULT now(),
  CHECK (rows_added + rows_unchanged + rows_rejected <= rows_total),
  UNIQUE (venue_id, id)
);

-- The review list. A row can break more than one rule.
CREATE TABLE import_issues (
  id          uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  venue_id    uuid NOT NULL,
  batch_id    uuid NOT NULL,
  row_number  integer NOT NULL CHECK (row_number >= 1),
  rule        text NOT NULL,                            -- a name from section 5
  detail      text NOT NULL,                            -- plain words for the owner
  row_data    jsonb NOT NULL,                           -- the row as it arrived. Never logged.
  UNIQUE (batch_id, row_number, rule),
  FOREIGN KEY (venue_id, batch_id) REFERENCES import_batches (venue_id, id) ON DELETE CASCADE
);
```

### Requests and quotes

```sql
CREATE TABLE requests (
  id          uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  venue_id    uuid NOT NULL REFERENCES venues ON DELETE CASCADE,
  requester_id  uuid,
  message     text NOT NULL CHECK (char_length(message) BETWEEN 1 AND 2000),
  fields      jsonb NOT NULL DEFAULT '{}',              -- each detail with its value and stated, assumed, or missing
  status      text NOT NULL DEFAULT 'received'
              CHECK (status IN ('received', 'processing', 'ready', 'needs_owner', 'quoted', 'closed')),
  created_at  timestamptz NOT NULL DEFAULT now(),
  UNIQUE (venue_id, id),
  FOREIGN KEY (venue_id, requester_id) REFERENCES requesters (venue_id, id) DEFERRABLE INITIALLY DEFERRED
);

-- A change makes a new version. Old versions are kept.
CREATE TABLE quotes (
  id              uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  venue_id        uuid NOT NULL,
  request_id      uuid NOT NULL,
  version         integer NOT NULL DEFAULT 1 CHECK (version >= 1),
  status          text NOT NULL DEFAULT 'draft'
                  CHECK (status IN ('draft', 'ready', 'approved', 'accepted', 'rejected', 'expired', 'replaced')),
  subtotal_cents  integer NOT NULL CHECK (subtotal_cents >= 0),
  discount_cents  integer NOT NULL DEFAULT 0 CHECK (discount_cents >= 0),
  total_cents     integer NOT NULL CHECK (total_cents >= 0),
  draft_text      text NOT NULL,                        -- the first draft. Never changed.
  draft_source    text NOT NULL CHECK (draft_source IN ('ai', 'saved', 'template')),
  reply_text      text NOT NULL,                        -- starts as the draft. The owner can edit it.
  reject_reason   text,
  rejected_at     timestamptz,
  created_at      timestamptz NOT NULL DEFAULT now(),
  CHECK (total_cents = subtotal_cents - discount_cents),
  UNIQUE (venue_id, id),
  UNIQUE (request_id, version),
  FOREIGN KEY (venue_id, request_id) REFERENCES requests (venue_id, id) ON DELETE CASCADE
);

-- What was asked for, what was wrong with it, and what is offered.
-- No conflict: offered is the same as requested.
-- Conflict with no swap: offered and price are empty.
CREATE TABLE quote_sessions (
  id                  uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  venue_id            uuid NOT NULL,
  quote_id            uuid NOT NULL,
  position            integer NOT NULL CHECK (position >= 1),
  requested_space_id  uuid NOT NULL,
  requested_during    tstzrange NOT NULL CHECK (NOT isempty(requested_during)),
  conflict_reason     text,
  offered_space_id    uuid,
  offered_during      tstzrange CHECK (NOT isempty(offered_during)),
  price_cents         integer CHECK (price_cents >= 0),
  CHECK (num_nonnulls(offered_space_id, offered_during, price_cents) IN (0, 3)),
  CHECK (conflict_reason IS NOT NULL
         OR (offered_during IS NOT NULL
             AND offered_during = requested_during
             AND offered_space_id = requested_space_id)),
  UNIQUE (quote_id, position),
  FOREIGN KEY (venue_id, quote_id)           REFERENCES quotes (venue_id, id) ON DELETE CASCADE,
  -- Deferred, so deleting a whole demo gym works but deleting a space in use does not.
  FOREIGN KEY (venue_id, requested_space_id) REFERENCES spaces (venue_id, id) DEFERRABLE INITIALLY DEFERRED,
  FOREIGN KEY (venue_id, offered_space_id)   REFERENCES spaces (venue_id, id) DEFERRABLE INITIALLY DEFERRED
);

-- A copy of the rules used, so an old total can always be explained.
CREATE TABLE price_snapshots (
  quote_id    uuid PRIMARY KEY,
  venue_id    uuid NOT NULL,
  rules       jsonb NOT NULL,
  steps       jsonb NOT NULL,
  created_at  timestamptz NOT NULL DEFAULT now(),
  FOREIGN KEY (venue_id, quote_id) REFERENCES quotes (venue_id, id) ON DELETE CASCADE
);

-- One per quote, so approving twice cannot count twice.
CREATE TABLE approvals (
  quote_id     uuid PRIMARY KEY,
  venue_id     uuid NOT NULL,
  approved_by  text NOT NULL DEFAULT 'demo_owner',      -- becomes a user in step 4
  approved_at  timestamptz NOT NULL DEFAULT now(),
  FOREIGN KEY (venue_id, quote_id) REFERENCES quotes (venue_id, id) ON DELETE CASCADE
);
```

### Policies

These three tables get their own migration in task 1.17, once the embedding size is known. Every other table here is created in 1.5.

```sql
-- A changed policy is a new version. Old ones are kept but never searched.
CREATE TABLE documents (
  id              uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  venue_id        uuid NOT NULL REFERENCES venues ON DELETE CASCADE,
  title           text NOT NULL,
  version         integer NOT NULL DEFAULT 1 CHECK (version >= 1),
  status          text NOT NULL CHECK (status IN ('active', 'archived')),
  effective_from  date NOT NULL,
  effective_to    date CHECK (effective_to >= effective_from),
  UNIQUE (venue_id, id),
  UNIQUE (venue_id, title, version)
);

CREATE TABLE passages (
  id           uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  venue_id     uuid NOT NULL,
  document_id  uuid NOT NULL,
  position     integer NOT NULL CHECK (position >= 1),
  section      text NOT NULL,
  body         text NOT NULL,
  embedding    vector(TBD) NOT NULL,                    -- TBD: set by the embedding model picked in 1.16
  keywords     tsvector GENERATED ALWAYS AS (to_tsvector('english', section || ' ' || body)) STORED,
  UNIQUE (venue_id, id),
  UNIQUE (document_id, position),
  FOREIGN KEY (venue_id, document_id) REFERENCES documents (venue_id, id) ON DELETE CASCADE
);

-- Every rule in a reply points at the exact words it came from.
CREATE TABLE quote_sources (
  quote_id     uuid NOT NULL,
  passage_id   uuid NOT NULL,
  venue_id     uuid NOT NULL,
  quoted_text  text NOT NULL,
  PRIMARY KEY (quote_id, passage_id, quoted_text),
  FOREIGN KEY (venue_id, quote_id)   REFERENCES quotes (venue_id, id) ON DELETE CASCADE,
  FOREIGN KEY (venue_id, passage_id) REFERENCES passages (venue_id, id) DEFERRABLE INITIALLY DEFERRED
);
```

### AI runs

These are the traces behind "How it works" and the AI part of the Numbers page. They hold masked text only. `saved` is the one real run recorded ahead of time for the sample request, so "Try it" is quick. It is shown as recorded and left out of `numbers_ai`.

```sql
CREATE TABLE runs (
  id              uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  venue_id        uuid NOT NULL,
  request_id      uuid NOT NULL,
  quote_id        uuid,                                 -- filled in when the draft is saved
  status          text NOT NULL CHECK (status IN ('running', 'done', 'fallback', 'failed', 'saved')),
  model           text NOT NULL,
  prompt_version  text NOT NULL,
  input_tokens    integer NOT NULL DEFAULT 0 CHECK (input_tokens >= 0),
  output_tokens   integer NOT NULL DEFAULT 0 CHECK (output_tokens >= 0),
  cost_microusd   bigint NOT NULL DEFAULT 0 CHECK (cost_microusd >= 0),
  problem         text,                                 -- such as timeout, bad_data, limit, check_failed
  started_at      timestamptz NOT NULL DEFAULT now(),
  finished_at     timestamptz,
  UNIQUE (venue_id, id),
  FOREIGN KEY (venue_id, request_id) REFERENCES requests (venue_id, id) ON DELETE CASCADE,
  FOREIGN KEY (venue_id, quote_id)   REFERENCES quotes (venue_id, id) DEFERRABLE INITIALLY DEFERRED
);

-- Asking twice at once makes one run.
CREATE UNIQUE INDEX runs_one_at_a_time ON runs (request_id) WHERE (status = 'running');

CREATE TABLE run_steps (
  id             uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  venue_id       uuid NOT NULL,
  run_id         uuid NOT NULL,
  position       integer NOT NULL CHECK (position >= 1),
  kind           text NOT NULL CHECK (kind IN ('read', 'model', 'tool', 'check')),
  name           text NOT NULL,                         -- such as search_rules
  input          jsonb NOT NULL,
  output         jsonb,
  error          text,
  duration_ms    integer NOT NULL CHECK (duration_ms >= 0),
  input_tokens   integer NOT NULL DEFAULT 0 CHECK (input_tokens >= 0),    -- 0 for steps that do not call the AI
  output_tokens  integer NOT NULL DEFAULT 0 CHECK (output_tokens >= 0),
  cost_microusd  bigint NOT NULL DEFAULT 0 CHECK (cost_microusd >= 0),
  UNIQUE (run_id, position),
  FOREIGN KEY (venue_id, run_id) REFERENCES runs (venue_id, id) ON DELETE CASCADE
);
```

### Outbox

Things to deliver after an approval. In step 1 the only kind is the CRM sync. Email joins in step 7.

```sql
CREATE TABLE outbox (
  id               uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  venue_id         uuid NOT NULL,
  quote_id         uuid NOT NULL,
  kind             text NOT NULL CHECK (kind IN ('crm_quote')),
  status           text NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'sent', 'failed')),
  attempts         integer NOT NULL DEFAULT 0 CHECK (attempts BETWEEN 0 AND 3),
  last_error       text,
  next_attempt_at  timestamptz NOT NULL DEFAULT now(),
  sent_at          timestamptz,
  UNIQUE (quote_id, kind),                              -- one quote, one sync. The row ID is the repeat-safe key sent to the CRM.
  -- Points at the approval, so nothing can be queued without one.
  FOREIGN KEY (quote_id) REFERENCES approvals (quote_id) ON DELETE CASCADE,
  FOREIGN KEY (venue_id, quote_id) REFERENCES quotes (venue_id, id) ON DELETE CASCADE
);
```

### Numbers views

The SQL is written in 1.21 and approved then. These are the columns. Days are in the gym's local time.

| View | Columns | Answers |
|---|---|---|
| `numbers_requests` | `venue_id`, `day`, `status`, `requests` | How many requests came in, and where they are now |
| `numbers_replies` | `venue_id`, `day`, `approved`, `rejected`, `approved_without_edits`, `median_minutes_to_approve` | How fast the owner answers, and how often the draft was good enough |
| `numbers_court_use` | `venue_id`, `day`, `space_name`, `open_minutes`, `booked_minutes` | How full the courts are. Full and half bookings are counted by unit, so nothing counts twice. |
| `numbers_ai` | `venue_id`, `day`, `runs`, `fallbacks`, `failures`, `median_ms`, `cost_microusd` | Whether the AI is working, and what it costs |
| `numbers_imports` | `venue_id`, `kind`, `rows_total`, `rows_added`, `rows_unchanged`, `rows_rejected` | How clean the imported data was |

**Every view is created `WITH (security_invoker = true)`.** Without it, a view runs as its owner and skips row-level security, so one gym could see another's numbers.

### The demo

```sql
-- Links a visitor's cookie to their copy of the gym. Only a hash is stored.
CREATE TABLE demo_sessions (
  token_hash  text PRIMARY KEY,
  venue_id    uuid NOT NULL UNIQUE REFERENCES venues ON DELETE CASCADE,
  expires_at  timestamptz NOT NULL
);

-- The key is a salted hash of the visitor's address. Never the address itself.
CREATE TABLE rate_limits (
  key           text NOT NULL,
  window_start  timestamptz NOT NULL,
  hits          integer NOT NULL DEFAULT 1 CHECK (hits >= 1),
  PRIMARY KEY (key, window_start)
);
```

### Indexes

Keys, unique rules, and the double booking rule already create their own indexes. These are the only extras:

```sql
CREATE INDEX closures_during_idx       ON closures USING gist (venue_id, during);
CREATE INDEX requests_inbox_idx        ON requests (venue_id, status, created_at DESC);
CREATE INDEX demo_sessions_expires_idx ON demo_sessions (expires_at);
CREATE INDEX passages_keywords_idx     ON passages USING gin (keywords);
CREATE INDEX outbox_pending_idx        ON outbox (venue_id, next_attempt_at) WHERE (status = 'pending');
```

There is no vector index. Search filters to one gym first, which leaves well under 100 passages, so a plain scan is exact and fast. Add one only if a measurement shows a need.

## 4. Who can read and write

**Three database users**

| User | Used for | Can do |
|---|---|---|
| `frontdesk_owner` | Migrations only | Everything |
| `frontdesk_setup` | Looking up demo visitors, copying the sample gym, limits, cleanup | All gyms. Never runs for anything else. |
| `frontdesk_app` | Every normal request | One gym at a time, only what the table below allows |

**What `frontdesk_app` can do in step 1**

| Tables | Read | Add | Change | Delete |
|---|---|---|---|---|
| Gym setup, prices, `documents`, `passages` | Yes | No | No | No |
| `requesters`, `reservations`, `reservation_units` (imports add to these) | Yes | Yes | No | No |
| `import_batches` | Yes | Yes | the three row counts | No |
| `requests` | Yes | Yes | `fields`, `status` | No |
| `quotes` | Yes | Yes | `status`, `reply_text`, `reject_reason`, `rejected_at` | No |
| `quote_sessions`, `price_snapshots`, `approvals`, `quote_sources`, `import_issues`, `run_steps` | Yes | Yes | No | No |
| `runs` | Yes | Yes | all but the IDs, model, prompt version, and start time | No |
| `outbox` ("Try again" sets `attempts` back to 0) | Yes | Yes | `status`, `attempts`, `last_error`, `next_attempt_at`, `sent_at` | No |
| Numbers views | Yes | No | No | No |
| `demo_sessions`, `rate_limits` | No | No | No | No |

Prices and the first draft on a quote can never be edited. A change makes a new version.

The AI's tools run as `frontdesk_app` in a read-only transaction, so a tool cannot write even if its code is wrong.

Imported bookings are the gym's own past records. They are the only bookings step 1 can add, and only through an import.

**How one gym is kept apart from another**

1. The API finds the gym from the visitor's cookie, or from the sign-in once there is one. Never from the URL or the request body.
2. It sets that gym for one transaction: `SELECT set_config('app.venue_id', :id, true)`
3. Row-level security hides every other gym's rows. If no gym is set, nothing is returned.

Each migration adds the rules and rights for its own tables. This is the 1.5 part:

```sql
DO $$
DECLARE t text;
BEGIN
  FOREACH t IN ARRAY ARRAY[
    'units', 'spaces', 'space_units', 'opening_hours', 'closures', 'rates', 'discounts',
    'reservations', 'reservation_units', 'requests', 'quotes', 'quote_sessions',
    'price_snapshots', 'approvals', 'requesters', 'import_batches', 'import_issues',
    'runs', 'run_steps', 'outbox']
  LOOP
    EXECUTE format('ALTER TABLE %I ENABLE ROW LEVEL SECURITY', t);
    EXECUTE format(
      'CREATE POLICY one_gym ON %I TO frontdesk_app
         USING      (venue_id = nullif(current_setting(''app.venue_id'', true), '''')::uuid)
         WITH CHECK (venue_id = nullif(current_setting(''app.venue_id'', true), '''')::uuid)', t);
    EXECUTE format('CREATE POLICY setup_all ON %I TO frontdesk_setup USING (true) WITH CHECK (true)', t);
  END LOOP;
END $$;

ALTER TABLE venues ENABLE ROW LEVEL SECURITY;
CREATE POLICY one_gym ON venues FOR SELECT TO frontdesk_app
  USING (id = nullif(current_setting('app.venue_id', true), '')::uuid);
CREATE POLICY setup_all ON venues TO frontdesk_setup USING (true) WITH CHECK (true);

GRANT SELECT ON venues, units, spaces, space_units, opening_hours, closures, rates, discounts,
  reservations, reservation_units, requests, quotes, quote_sessions, price_snapshots, approvals,
  requesters, import_batches, import_issues, runs, run_steps, outbox
  TO frontdesk_app;
GRANT INSERT ON requests, quotes, quote_sessions, price_snapshots, approvals, requesters, reservations,
  reservation_units, import_batches, import_issues, runs, run_steps, outbox TO frontdesk_app;
GRANT UPDATE (fields, status) ON requests TO frontdesk_app;
GRANT UPDATE (status, reply_text, reject_reason, rejected_at) ON quotes TO frontdesk_app;
GRANT UPDATE (rows_added, rows_unchanged, rows_rejected) ON import_batches TO frontdesk_app;
GRANT UPDATE (quote_id, status, input_tokens, output_tokens, cost_microusd, problem, finished_at)
  ON runs TO frontdesk_app;
GRANT UPDATE (status, attempts, last_error, next_attempt_at, sent_at) ON outbox TO frontdesk_app;
-- Covers only tables that exist now. Later migrations grant their own.
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO frontdesk_setup;
```

The 1.17 part, in the same migration as the policy tables:

```sql
DO $$
DECLARE t text;
BEGIN
  FOREACH t IN ARRAY ARRAY['documents', 'passages', 'quote_sources']
  LOOP
    EXECUTE format('ALTER TABLE %I ENABLE ROW LEVEL SECURITY', t);
    EXECUTE format(
      'CREATE POLICY one_gym ON %I TO frontdesk_app
         USING      (venue_id = nullif(current_setting(''app.venue_id'', true), '''')::uuid)
         WITH CHECK (venue_id = nullif(current_setting(''app.venue_id'', true), '''')::uuid)', t);
    EXECUTE format('CREATE POLICY setup_all ON %I TO frontdesk_setup USING (true) WITH CHECK (true)', t);
  END LOOP;
END $$;

GRANT SELECT ON documents, passages, quote_sources TO frontdesk_app;
GRANT INSERT ON quote_sources TO frontdesk_app;
GRANT SELECT, INSERT, UPDATE, DELETE ON documents, passages, quote_sources TO frontdesk_setup;
```

The Numbers views get `GRANT SELECT` to `frontdesk_app` in 1.21, when they are created.

The three users and the `vector` extension are created once per database, outside the migrations. The users have passwords, and `vector` needs more rights than `frontdesk_owner` has.

## 5. What the code must check

The database cannot catch these, so each needs a test:

- A quote's total matches its sessions and its price snapshot
- Swaps in one quote do not overlap each other
- A quote's status only moves in the allowed direction (`DESIGN.md` section 9)
- A `reservation_units` row exists for every unit the space uses
- A space's `court_size` matches the units it uses
- Every `quoted_text` is word for word in its passage, and the passage is from an active document in effect today
- An import's three counts add up to its total when it finishes

**Import files.** CSV with a header row. Dates and times are in the gym's local time.

| File | Columns | Required |
|---|---|---|
| Customers | `name`, `email`, `phone` | `name`, and one of `email` or `phone`. If both are there, the email is kept. |
| Bookings | `booking_id`, `customer_contact`, `court`, `date`, `start`, `end`, `label` | All. `booking_id` is saved as `external_ref`, so the same file twice adds nothing. |

**Import rules.** Each one is a name in `import_issues.rule`, with a bad row in the sample files that trips it:

| Rule | Catches |
|---|---|
| `missing_value` | A required column is empty |
| `bad_contact` | An email or phone that cannot be right |
| `bad_date` | A date or time that does not exist or cannot be read |
| `end_before_start` | A booking that ends before it starts |
| `unknown_court` | A court name the gym does not have |
| `unknown_customer` | A booking whose customer is not in FrontDesk |
| `repeated_in_file` | The same customer or booking twice in one file. The first one is kept. |
| `overlaps_booking` | A booking on court time that is already taken |

## 6. Sample gym

- Two halves, sold as full court, half court A, and half court B
- Open every day. Full court is $70 an hour.
- 10% off for 20 or more sessions
- Existing bookings that clash with exactly 3 of the 22 sample sessions, with an open swap at the same rate for each

The total stays $3,080, then $2,772, because all 22 sessions keep a time at $70 an hour.

The sample also has made-up customers, about 40 past requests over the 8 weeks before the season request, and about 10 policy documents with one old version. Its only AI run is the recorded one for the sample request, marked `saved`. AI numbers come only from runs made in that demo.

The template gym is stored around the January 12, 2027 season. Each demo copy is shifted by whole weeks from today (`DESIGN.md` section 17).

## 7. Still to decide

| Question | By | Suggested answer |
|---|---|---|
| Does Neon's free plan allow three separate users? | Task 1.3 | Confirm it does. If not, stop and ask Ariya. |
| How many numbers are in one embedding? | Task 1.16 | Set by the embedding model that comes with the chosen AI provider |
| Can Neon's admin role create the `vector` extension? Locally `frontdesk_owner` cannot (checked December 30), so it is created with the database users. | Task 1.5 | Create it there the same way, and confirm |
| How long does a visitor's copy last? | Task 1.13 | 24 hours |

## 8. Approval

- [ ] Ariya approves the step 1 schema (Draft 2)
