"""Step 1 tables and access rules, except the three policy tables (task 1.17).

The SQL is docs/BACKEND-SCHEMA.md sections 3 and 4.
"""

from migrations.run import run_sql

revision = "0001"
down_revision = None

UP = """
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

CREATE INDEX closures_during_idx       ON closures USING gist (venue_id, during);
CREATE INDEX requests_inbox_idx        ON requests (venue_id, status, created_at DESC);
CREATE INDEX demo_sessions_expires_idx ON demo_sessions (expires_at);
CREATE INDEX outbox_pending_idx        ON outbox (venue_id, next_attempt_at) WHERE (status = 'pending');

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

-- Alembic's own table. The line above includes it, and frontdesk_setup has no business there.
REVOKE ALL ON alembic_version FROM frontdesk_setup;
"""

DOWN = """
DROP TABLE
  rate_limits,
  demo_sessions,
  outbox,
  run_steps,
  runs,
  approvals,
  price_snapshots,
  quote_sessions,
  quotes,
  requests,
  import_issues,
  import_batches,
  reservation_units,
  reservations,
  requesters,
  discounts,
  rates,
  closures,
  opening_hours,
  space_units,
  spaces,
  units,
  venues
CASCADE;
"""


def upgrade() -> None:
    run_sql(UP)


def downgrade() -> None:
    run_sql(DOWN)
