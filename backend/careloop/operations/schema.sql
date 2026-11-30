-- Quantities are opening balances. Transfer events move custody without changing
-- the source lot's identity, expiry or opening balance on a restart.
CREATE TABLE IF NOT EXISTS careloop_batches (
    batch_id text PRIMARY KEY,
    hospital text NOT NULL,
    expires_on date NOT NULL,
    opening_quantity integer NOT NULL CHECK (opening_quantity >= 0),
    protected integer NOT NULL CHECK (protected >= 0),
    local_commitments integer NOT NULL CHECK (local_commitments >= 0),
    eligible boolean NOT NULL,
    CHECK (protected + local_commitments <= opening_quantity)
);

CREATE TABLE IF NOT EXISTS careloop_cases (
    case_id text PRIMARY KEY,
    local_batch_id text NOT NULL REFERENCES careloop_batches,
    batch_id text NOT NULL REFERENCES careloop_batches,
    session_at timestamptz NOT NULL,
    eligible integer NOT NULL CHECK (eligible >= 0),
    capacity integer NOT NULL CHECK (capacity >= 0),
    per_patient integer NOT NULL CHECK (per_patient > 0),
    staff boolean,
    room boolean,
    budget integer NOT NULL CHECK (budget >= 0),
    session_cost integer NOT NULL CHECK (session_cost >= 0),
    purchase_at timestamptz NOT NULL,
    purchase_expiry date NOT NULL,
    purchase_quantity integer NOT NULL CHECK (purchase_quantity > 0),
    purchase_unit_cost integer NOT NULL CHECK (purchase_unit_cost >= 0),
    transfer_at timestamptz NOT NULL,
    transfer_quantity integer NOT NULL CHECK (transfer_quantity > 0),
    transfer_unit_cost integer NOT NULL CHECK (transfer_unit_cost >= 0),
    CHECK (batch_id <> local_batch_id),
    UNIQUE (case_id, batch_id)
);

-- An outstanding reservation excludes the quantity from other cases, but
-- does not credit the recipient. Only the separate receipt timestamp does.
CREATE TABLE IF NOT EXISTS careloop_transfers (
    case_id text PRIMARY KEY,
    batch_id text NOT NULL,
    quantity integer NOT NULL CHECK (quantity > 0),
    reserved_at timestamptz NOT NULL DEFAULT statement_timestamp(),
    received_at timestamptz,
    FOREIGN KEY (case_id, batch_id) REFERENCES careloop_cases (case_id, batch_id)
);
CREATE INDEX IF NOT EXISTS careloop_transfers_by_batch ON careloop_transfers (batch_id);

CREATE TABLE IF NOT EXISTS careloop_demo_sessions (
    case_id text PRIMARY KEY REFERENCES careloop_cases ON DELETE CASCADE,
    coordinator_token_hash text NOT NULL UNIQUE,
    stores_token_hash text NOT NULL UNIQUE,
    expires_at timestamptz NOT NULL
);
