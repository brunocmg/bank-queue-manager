-- Bank queue manager: schema for plain PostgreSQL (tested on PostgreSQL 17 / Neon).
-- Safe to run more than once.
--
-- Every customer and service belongs to a room. A real branch uses the single room
-- 'main'; the public demo gives each visitor a throwaway room, so visitors never see
-- or change each other's queue.

DO $$
BEGIN
    CREATE TYPE customer_status AS ENUM ('waiting', 'in_service', 'served', 'cancelled');
EXCEPTION WHEN duplicate_object THEN NULL;
END $$;

-- 0 = aged 80+, 1 = standard priority, 2 = conventional
CREATE TABLE IF NOT EXISTS priority_levels (
    id          INT PRIMARY KEY,
    name        VARCHAR(30) NOT NULL UNIQUE,
    description VARCHAR(255)
);

-- Legal reasons for each level (Laws 13.466/2017, 10.048/2000, 12.764/2012)
CREATE TABLE IF NOT EXISTS priority_reasons (
    id                SERIAL PRIMARY KEY,
    priority_level_id INT NOT NULL REFERENCES priority_levels (id),
    description       VARCHAR(255) NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS rooms (
    id           VARCHAR(40) PRIMARY KEY,
    created_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
    last_seen_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Position of the 2:1 cycle (step 0 = standard priority, 1 = conventional; count = calls
-- made in this step). Stored so the cycle survives app restarts and is shared by servers.
ALTER TABLE rooms ADD COLUMN IF NOT EXISTS cycle_step  SMALLINT NOT NULL DEFAULT 0 CHECK (cycle_step IN (0, 1));
ALTER TABLE rooms ADD COLUMN IF NOT EXISTS cycle_count SMALLINT NOT NULL DEFAULT 0 CHECK (cycle_count >= 0);

CREATE TABLE IF NOT EXISTS customers (
    id             UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    room           VARCHAR(40) NOT NULL REFERENCES rooms (id) ON DELETE CASCADE,
    ticket         INT NOT NULL,  -- number shown on the panel, starts at 1 in each room
    name           VARCHAR(120) NOT NULL,
    cpf            VARCHAR(14),
    birth_date     DATE,
    priority_level INT NOT NULL REFERENCES priority_levels (id),
    reason         VARCHAR(255),
    status         customer_status NOT NULL DEFAULT 'waiting',
    arrived_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (room, ticket)
);

-- Fast lookup of who is waiting, already in call order.
CREATE INDEX IF NOT EXISTS customers_waiting_idx
    ON customers (room, arrived_at, ticket)
    WHERE status = 'waiting';

-- One row per call at a counter (guichê).
CREATE TABLE IF NOT EXISTS services (
    id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    room        VARCHAR(40) NOT NULL REFERENCES rooms (id) ON DELETE CASCADE,
    customer_id UUID NOT NULL REFERENCES customers (id) ON DELETE CASCADE,
    counter     INT NOT NULL CHECK (counter > 0),
    called_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
    finished_at TIMESTAMPTZ
);

-- The database itself guarantees one open service per counter in each room,
-- even with several app servers.
CREATE UNIQUE INDEX IF NOT EXISTS services_one_open_per_counter
    ON services (room, counter)
    WHERE finished_at IS NULL;

CREATE INDEX IF NOT EXISTS services_room_called_at_idx ON services (room, called_at DESC);

-- Business-rule errors use custom SQLSTATE codes so the app can show them in the user's
-- language: BQ001 counter busy, BQ002 customer already called, BQ003 cycle moved,
-- BQ004 no open service at the counter.

-- Earlier versions of call_customer (replaced by the one below).
DROP FUNCTION IF EXISTS call_customer(UUID, INT);
DROP FUNCTION IF EXISTS call_customer(VARCHAR, UUID, INT);

-- Call a customer: mark as in service, save the new cycle position and open the service
-- row, all in one transaction. Fails if the counter is busy, if the customer is no longer
-- waiting in this room, or if the cycle moved since the app read it (another counter or
-- server called someone in between); the app then reloads and tries again.
CREATE OR REPLACE FUNCTION call_customer(
    p_room VARCHAR, p_customer_id UUID, p_counter INT,
    p_step_before INT, p_count_before INT, p_step_after INT, p_count_after INT
)
RETURNS services
LANGUAGE plpgsql
AS $$
DECLARE
    v_service services;
BEGIN
    IF EXISTS (SELECT 1 FROM services
                WHERE room = p_room AND counter = p_counter AND finished_at IS NULL) THEN
        RAISE EXCEPTION 'O guichê % ainda tem um atendimento em andamento. Finalize-o antes de chamar o próximo.', p_counter
            USING ERRCODE = 'BQ001';
    END IF;

    UPDATE customers SET status = 'in_service'
     WHERE id = p_customer_id AND room = p_room AND status = 'waiting';
    IF NOT FOUND THEN
        RAISE EXCEPTION 'Este cliente já foi chamado por outro guichê.' USING ERRCODE = 'BQ002';
    END IF;

    UPDATE rooms SET cycle_step = p_step_after, cycle_count = p_count_after
     WHERE id = p_room AND cycle_step = p_step_before AND cycle_count = p_count_before;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'A fila mudou enquanto você chamava. Tente de novo.' USING ERRCODE = 'BQ003';
    END IF;

    INSERT INTO services (room, customer_id, counter)
    VALUES (p_room, p_customer_id, p_counter)
    RETURNING * INTO v_service;

    RETURN v_service;
END;
$$;

-- Finish the open service of a counter and mark the customer as served.
CREATE OR REPLACE FUNCTION finish_service(p_room VARCHAR, p_counter INT)
RETURNS services
LANGUAGE plpgsql
AS $$
DECLARE
    v_service services;
BEGIN
    UPDATE services SET finished_at = now()
     WHERE room = p_room AND counter = p_counter AND finished_at IS NULL
    RETURNING * INTO v_service;

    IF v_service.id IS NULL THEN
        RAISE EXCEPTION 'O guichê % não tem atendimento em andamento.', p_counter USING ERRCODE = 'BQ004';
    END IF;

    UPDATE customers SET status = 'served' WHERE id = v_service.customer_id;
    RETURN v_service;
END;
$$;
