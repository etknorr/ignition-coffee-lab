-- Roastery application tables: batches, batch_series, batch_events.
-- This is the same DDL the lab applies through
-- scripts/setup_roastery_db.py; the two must be kept in step. The
-- statements are idempotent (IF NOT EXISTS), matching the script.
--
-- batches: one row per finished roast. Relational columns only for
-- listing and sorting; the full batch document lives in the `data`
-- JSONB column. batch_series: the roast curve, one row per sample,
-- keyed by batch_number. batch_events: one row per control button
-- press captured during a roast.

-- Connect to the application database (created by 01).
\c db

CREATE TABLE IF NOT EXISTS batches (
    id            BIGSERIAL PRIMARY KEY,
    batch_number  INTEGER NOT NULL UNIQUE,
    roast_start   TIMESTAMPTZ,
    roast_end     TIMESTAMPTZ,
    bean_name     TEXT,
    drop_temp_f   DOUBLE PRECISION,
    data          JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS batch_series (
    id            BIGSERIAL PRIMARY KEY,
    batch_number  INTEGER NOT NULL REFERENCES batches(batch_number)
                  ON DELETE CASCADE,
    t_offset_sec  INTEGER NOT NULL,
    sample_ts     TIMESTAMPTZ,
    bean_temp_f   DOUBLE PRECISION,
    rate_of_rise_f DOUBLE PRECISION,
    fan_level     INTEGER,
    heat_level    INTEGER
);

CREATE INDEX IF NOT EXISTS batch_series_batch_idx
    ON batch_series (batch_number, t_offset_sec);

CREATE TABLE IF NOT EXISTS batch_events (
    id            BIGSERIAL PRIMARY KEY,
    batch_number  INTEGER NOT NULL,
    action        TEXT NOT NULL,
    t_offset_sec  INTEGER,
    bean_temp_f   DOUBLE PRECISION,
    rate_of_rise_f DOUBLE PRECISION,
    fan_level     INTEGER,
    heat_level    INTEGER,
    pressed_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
    press_counter BIGINT
);

CREATE INDEX IF NOT EXISTS batch_events_batch_idx
    ON batch_events (batch_number, pressed_at);

-- Polish round 3 (HUNT-22): press_counter carries the
-- ActionCounter value of the press that wrote the row. The
-- unique index is the dedupe key for the library reconcile
-- fallback: a (batch_number, press_counter) pair can exist
-- exactly once, whoever wrote it. Rows written before this
-- column existed keep NULL, and NULLs never conflict.
ALTER TABLE batch_events
    ADD COLUMN IF NOT EXISTS press_counter BIGINT;

CREATE UNIQUE INDEX IF NOT EXISTS batch_events_press_counter_uidx
    ON batch_events (batch_number, press_counter);

-- Polish round 41: green bean stock (lite), the local take
-- on Artisan Plus stock. One row per bean name, grams on
-- hand; written only through the Roastery/Stock named
-- queries from the roastery library. (Added to this file
-- in polish round 42, HUNT-274: the DDL landed in the lab
-- script only, so a fresh Docker database had no table
-- and every Stock query faulted.)
CREATE TABLE IF NOT EXISTS bean_stock (
    bean_name   TEXT PRIMARY KEY,
    stock_g     DOUBLE PRECISION NOT NULL DEFAULT 0,
    updated_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Polish round 43: saved blend recipes, completing the
-- round 41 blend calculator. One row per recipe name:
-- the blend total and the three component names and
-- percents the calculator tags hold; written only
-- through the Roastery/Blends named queries from the
-- roastery library.
CREATE TABLE IF NOT EXISTS blend_recipes (
    recipe_name TEXT PRIMARY KEY,
    total_g     DOUBLE PRECISION NOT NULL DEFAULT 0,
    name1       TEXT NOT NULL DEFAULT '',
    pct1        DOUBLE PRECISION NOT NULL DEFAULT 0,
    name2       TEXT NOT NULL DEFAULT '',
    pct2        DOUBLE PRECISION NOT NULL DEFAULT 0,
    name3       TEXT NOT NULL DEFAULT '',
    pct3        DOUBLE PRECISION NOT NULL DEFAULT 0,
    updated_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Polish round 45: roast schedule lite, a manual
-- to-roast list. One row per planned roast (the same
-- bean can appear more than once, so the key is a
-- surrogate id, not the bean name): bean, target
-- charge weight, a free note and a done flag; written
-- only through the Roastery/Schedule named queries
-- from the roastery library.
CREATE TABLE IF NOT EXISTS roast_schedule (
    id          SERIAL PRIMARY KEY,
    bean_name   TEXT NOT NULL,
    target_g    DOUBLE PRECISION NOT NULL DEFAULT 0,
    note        TEXT NOT NULL DEFAULT '',
    done        BOOLEAN NOT NULL DEFAULT FALSE,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);
