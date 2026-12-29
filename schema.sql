CREATE TABLE IF NOT EXISTS students (
    roll_no    TEXT PRIMARY KEY,
    name       TEXT NOT NULL,
    programme  TEXT NOT NULL,
    semester   INTEGER NOT NULL CHECK (semester BETWEEN 1 AND 8),
    email      TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS courses (
    course_code TEXT PRIMARY KEY,
    title       TEXT NOT NULL,
    semester    INTEGER NOT NULL CHECK (semester BETWEEN 1 AND 8)
);

-- One row per student per course.
CREATE TABLE IF NOT EXISTS attendance (
    roll_no          TEXT NOT NULL REFERENCES students(roll_no),
    course_code      TEXT NOT NULL REFERENCES courses(course_code),
    classes_held     INTEGER NOT NULL CHECK (classes_held > 0),
    classes_attended INTEGER NOT NULL
        CHECK (classes_attended BETWEEN 0 AND classes_held),
    PRIMARY KEY (roll_no, course_code)
);

-- What a student owes: one row per instalment, in whole rupees.
CREATE TABLE IF NOT EXISTS fees (
    roll_no    TEXT NOT NULL REFERENCES students(roll_no),
    instalment INTEGER NOT NULL CHECK (instalment IN (1, 2)),
    amount_due INTEGER NOT NULL CHECK (amount_due > 0),
    due_date   TEXT NOT NULL,              -- YYYY-MM-DD
    PRIMARY KEY (roll_no, instalment)
);

-- What a student paid. An instalment can have no payments, one or several.
CREATE TABLE IF NOT EXISTS payments (
    receipt_no TEXT PRIMARY KEY,
    roll_no    TEXT NOT NULL,
    instalment INTEGER NOT NULL,
    amount     INTEGER NOT NULL CHECK (amount > 0),
    paid_on    TEXT NOT NULL,              -- YYYY-MM-DD
    FOREIGN KEY (roll_no, instalment) REFERENCES fees(roll_no, instalment)
);

-- Filled by the agent in a later stage, after a person approves.
CREATE TABLE IF NOT EXISTS tickets (
    ticket_id  INTEGER PRIMARY KEY,
    roll_no    TEXT NOT NULL REFERENCES students(roll_no),
    category   TEXT NOT NULL,
    summary    TEXT NOT NULL,
    status     TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'closed')),
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- Rows the last import refused, and why.
CREATE TABLE IF NOT EXISTS rejected_rows (
    sheet     TEXT NOT NULL,
    excel_row INTEGER NOT NULL,
    reason    TEXT NOT NULL,
    raw_data  TEXT NOT NULL
);
