PRAGMA foreign_keys = ON;
BEGIN;

CREATE TABLE organizer (
    id INTEGER PRIMARY KEY CHECK (id BETWEEN 1 AND 2147483647),
    inn TEXT NOT NULL UNIQUE CHECK (
        length(inn) IN (10, 12) AND inn NOT GLOB '*[^0-9]*'
    ),
    name TEXT NOT NULL CHECK (length(trim(name)) > 0)
) STRICT;

CREATE TABLE request (
    id INTEGER PRIMARY KEY CHECK (id BETWEEN 1 AND 2147483647),
    organizer_id INTEGER NOT NULL REFERENCES organizer(id) ON DELETE RESTRICT,
    number TEXT NOT NULL UNIQUE CHECK (length(trim(number)) > 0),
    approval_date TEXT NOT NULL CHECK (date(approval_date, '+0 days') IS approval_date)
) STRICT;

CREATE TABLE train (
    number TEXT PRIMARY KEY CHECK (length(trim(number)) > 0),
    request_id INTEGER NOT NULL REFERENCES request(id) ON DELETE RESTRICT,
    departure_date TEXT NOT NULL CHECK (date(departure_date, '+0 days') IS departure_date),
    max_length_m REAL NOT NULL CHECK (max_length_m > 0)
) STRICT;

CREATE TABLE container_type (
    code TEXT PRIMARY KEY CHECK (length(trim(code)) > 0),
    length_ft INTEGER NOT NULL CHECK (length_ft IN (20, 40)),
    max_gross_mass REAL NOT NULL CHECK (max_gross_mass > 0)
) STRICT;

CREATE TABLE container (
    number TEXT PRIMARY KEY CHECK (length(trim(number)) > 0),
    request_id INTEGER NOT NULL REFERENCES request(id) ON DELETE RESTRICT,
    type_code TEXT NOT NULL REFERENCES container_type(code) ON DELETE RESTRICT,
    gross_mass REAL NOT NULL CHECK (gross_mass > 0),
    dest_station TEXT NOT NULL CHECK (length(trim(dest_station)) > 0)
) STRICT;

CREATE TABLE platform_model (
    code TEXT PRIMARY KEY CHECK (length(trim(code)) > 0),
    length_m REAL NOT NULL CHECK (length_m > 0),
    length_ft INTEGER NOT NULL CHECK (length_ft BETWEEN 1 AND 2147483647 AND length_ft % 20 = 0),
    load_capacity REAL NOT NULL CHECK (load_capacity > 0),
    max_teu REAL NOT NULL CHECK (max_teu > 0)
) STRICT;

CREATE TABLE platform (
    number TEXT PRIMARY KEY CHECK (length(trim(number)) > 0),
    model_code TEXT NOT NULL REFERENCES platform_model(code) ON DELETE RESTRICT,
    stops_layout TEXT NOT NULL CHECK (
        stops_layout <> '' AND replace(replace('+' || stops_layout, '+20', ''), '+40', '') = ''
    )
) STRICT;

CREATE TABLE train_platform (
    train_number TEXT NOT NULL REFERENCES train(number) ON DELETE CASCADE,
    platform_number TEXT NOT NULL REFERENCES platform(number) ON DELETE RESTRICT,
    order_no INTEGER NOT NULL CHECK (order_no BETWEEN 1 AND 2147483647),
    PRIMARY KEY (train_number, platform_number),
    UNIQUE (train_number, order_no)
) STRICT;

CREATE TABLE load_plan (
    id TEXT PRIMARY KEY CHECK (length(trim(id)) > 0),
    train_number TEXT NOT NULL REFERENCES train(number) ON DELETE RESTRICT,
    created_at TEXT NOT NULL CHECK (
        strftime('%Y-%m-%dT%H:%M', created_at, '+0 days') IS created_at
    )
) STRICT;

CREATE TABLE placement (
    plan_id TEXT NOT NULL REFERENCES load_plan(id) ON DELETE CASCADE,
    container_number TEXT NOT NULL REFERENCES container(number) ON DELETE RESTRICT,
    platform_number TEXT NOT NULL REFERENCES platform(number) ON DELETE RESTRICT,
    slot_no INTEGER NOT NULL CHECK (slot_no BETWEEN 1 AND 2147483647),
    PRIMARY KEY (plan_id, container_number),
    UNIQUE (plan_id, platform_number, slot_no)
) STRICT;

CREATE INDEX idx_container_request ON container(request_id, number);
CREATE INDEX idx_load_plan_train ON load_plan(train_number);

COMMIT;
