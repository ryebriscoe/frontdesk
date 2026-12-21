# FrontDesk Backend Schema

**Status:** Draft 1. Covers roadmap step 1 only, waiting for Ariya's approval.
**Builds:** `DESIGN.md` sections 6, 8, 9, and 10

**Rule:** no table or column goes in the code unless it is here first. Change this file, get approval, then write the migration.

The tables for each later step are added here right before that step is built.

---

## 1. Rules for every table

- **IDs** are UUIDs. Random IDs cannot be guessed in a link.
- **Money** is whole cents in an `integer`. Never a decimal.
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
```

`rate_limits` stands alone. It holds no gym data.

## 3. Tables for step 1

### The gym

```sql
CREATE EXTENSION IF NOT EXISTS btree_gist;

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

### Bookings

In step 1 this holds only the sample gym's existing bookings. Approving a quote does not book anything until step 4. The double booking rule is on from the first day.

```sql
CREATE TABLE reservations (
  id          uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  venue_id    uuid NOT NULL,
  space_id    uuid NOT NULL,
  label       text NOT NULL,                            -- such as "Youth league"
  status      text NOT NULL CHECK (status IN ('held', 'booked', 'released')),
  created_at  timestamptz NOT NULL DEFAULT now(),
  UNIQUE (venue_id, id),
  FOREIGN KEY (venue_id, space_id) REFERENCES spaces (venue_id, id) ON DELETE CASCADE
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

### Requests and quotes

```sql
CREATE TABLE requests (
  id          uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  venue_id    uuid NOT NULL REFERENCES venues ON DELETE CASCADE,
  message     text NOT NULL CHECK (char_length(message) BETWEEN 1 AND 2000),
  fields      jsonb NOT NULL DEFAULT '{}',              -- weekdays, times, dates, space
  status      text NOT NULL DEFAULT 'received'
              CHECK (status IN ('received', 'processing', 'ready', 'needs_owner', 'quoted', 'closed')),
  created_at  timestamptz NOT NULL DEFAULT now(),
  UNIQUE (venue_id, id)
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
  reply_text      text NOT NULL,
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
```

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
| Gym setup, prices, and bookings | Yes | No | No | No |
| `requests` | Yes | Yes | `fields`, `status` | No |
| `quotes` | Yes | Yes | `status`, `reply_text` | No |
| `quote_sessions`, `price_snapshots`, `approvals` | Yes | Yes | No | No |
| `demo_sessions`, `rate_limits` | No | No | No | No |

Prices on a quote can never be edited. A change makes a new version.

**How one gym is kept apart from another**

1. The API finds the gym from the visitor's cookie, or from the sign-in once there is one. Never from the URL or the request body.
2. It sets that gym for one transaction: `SELECT set_config('app.venue_id', :id, true)`
3. Row-level security hides every other gym's rows. If no gym is set, nothing is returned.

```sql
DO $$
DECLARE t text;
BEGIN
  FOREACH t IN ARRAY ARRAY[
    'units', 'spaces', 'space_units', 'opening_hours', 'closures', 'rates', 'discounts',
    'reservations', 'reservation_units', 'requests', 'quotes', 'quote_sessions',
    'price_snapshots', 'approvals']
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
  reservations, reservation_units, requests, quotes, quote_sessions, price_snapshots, approvals
  TO frontdesk_app;
GRANT INSERT ON requests, quotes, quote_sessions, price_snapshots, approvals TO frontdesk_app;
GRANT UPDATE (fields, status) ON requests TO frontdesk_app;
GRANT UPDATE (status, reply_text) ON quotes TO frontdesk_app;
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO frontdesk_setup;
```

The three users are created once per database, outside the migrations, because they have passwords.

## 5. What the code must check

The database cannot catch these, so each needs a test:

- A quote's total matches its sessions and its price snapshot
- Swaps in one quote do not overlap each other
- A quote's status only moves in the allowed direction (`DESIGN.md` section 9)
- A `reservation_units` row exists for every unit the space uses

## 6. Sample gym

- Two halves, sold as full court, half court A, and half court B
- Open every day. Full court is $70 an hour.
- 10% off for 20 or more sessions
- Existing bookings that clash with exactly 3 of the 22 sample sessions, with an open swap at the same rate for each

The total stays $3,080, then $2,772, because all 22 sessions keep a time at $70 an hour.

The template gym is stored around the January 12, 2027 season. Each demo copy is shifted by whole weeks from today (`DESIGN.md` section 17).

## 7. Still to decide

| Question | By | Suggested answer |
|---|---|---|
| Does Neon's free plan allow three separate users? | Task 1.3 | Confirm it does. If not, stop and ask Ariya. |
| How does code tell a full court from a half court? | Step 2 | Add a court size to `spaces`. Until then, see `DESIGN.md` section 8. |
| How long does a visitor's copy last? | Task 1.13 | 24 hours |

## 8. Approval

- [ ] Ariya approves the step 1 schema
