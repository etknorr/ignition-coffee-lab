#!/usr/bin/env python3
"""Idempotent DDL for the Roastery v3 batch store (Postgres).

Data model (Eric's design, 2026-11-12):
- batches: one row per finished roast. Relational columns only for
  what gets listed, sorted, and filtered (batch_number is the human
  number and is UNIQUE; id is a surrogate primary key). Everything
  else about the batch (full metadata set, events with times and
  temps, phase durations, DTR, AUC, weights, roast degree, target
  profile, notes) lives in the `data` JSONB document, assembled and
  disassembled by the roastery scripting library, so the batch
  schema can evolve without migrations.
- batch_series: the roast curve for a batch, one row per sample,
  keyed by batch_number (foreign key, ON DELETE CASCADE). This is
  what "View as Background" reads, so every batch carries its own
  curve like an Artisan roast file.

Connection parameters come from the environment:
  ROASTERY_PGHOST (default localhost), ROASTERY_PGPORT (5432),
  ROASTERY_PGDB (db), ROASTERY_PGUSER (ignition),
  ROASTERY_PGPASSWORD (no default; for the lab, the password file
  at ROASTERY_PGPASSWORD_FILE is read instead when set).

Run with any python3; it shells out to psql.
"""
import os
import subprocess
import sys

DDL = """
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

-- v4: one row per control button press (Eric, 2026-11-12: the
-- button presses are the trigger). Written by the press capture
-- path (a SQLBridge transaction group when one is authored, else
-- the roastery library through the Events/InsertPress named
-- query); read back only through named queries.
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
-- queries from the roastery library.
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
"""


def main():
    password = os.environ.get("ROASTERY_PGPASSWORD")
    pw_file = os.environ.get("ROASTERY_PGPASSWORD_FILE")
    if not password and pw_file:
        with open(pw_file) as f:
            password = f.read().strip()
    if not password:
        sys.exit("Set ROASTERY_PGPASSWORD or ROASTERY_PGPASSWORD_FILE.")
    env = dict(os.environ)
    env["PGPASSWORD"] = password
    cmd = [
        "psql",
        "-h", os.environ.get("ROASTERY_PGHOST", "localhost"),
        "-p", os.environ.get("ROASTERY_PGPORT", "5432"),
        "-U", os.environ.get("ROASTERY_PGUSER", "ignition"),
        "-d", os.environ.get("ROASTERY_PGDB", "db"),
        "-v", "ON_ERROR_STOP=1",
        "-c", DDL,
    ]
    result = subprocess.run(cmd, env=env, capture_output=True, text=True)
    sys.stdout.write(result.stdout)
    sys.stderr.write(result.stderr)
    if result.returncode != 0:
        sys.exit(result.returncode)
    print("Roastery batch store DDL applied (idempotent).")


if __name__ == "__main__":
    main()
