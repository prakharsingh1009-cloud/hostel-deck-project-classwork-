BEGIN;

CREATE TABLE IF NOT EXISTS categories (
    cat_id INTEGER PRIMARY KEY,
    name TEXT NOT NULL COLLATE NOCASE UNIQUE
        CHECK (length(trim(name)) BETWEEN 1 AND 48),
    handler TEXT NOT NULL
        CHECK (length(trim(handler)) BETWEEN 1 AND 72)
);

CREATE TABLE IF NOT EXISTS tickets (
    ticket_id INTEGER PRIMARY KEY,
    cat_id INTEGER NOT NULL REFERENCES categories(cat_id),
    student_name TEXT NOT NULL
        CHECK (length(trim(student_name)) BETWEEN 1 AND 72),
    room_no TEXT NOT NULL
        CHECK (length(trim(room_no)) BETWEEN 1 AND 24),
    description TEXT NOT NULL
        CHECK (length(trim(description, char(9) || char(10) || char(13) || ' ')) BETWEEN 1 AND 1000),
    status TEXT NOT NULL DEFAULT 'open'
        CHECK (status IN ('open', 'in_progress', 'closed')),
    raised_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_tickets_cat_id ON tickets(cat_id);
CREATE INDEX IF NOT EXISTS idx_tickets_status ON tickets(status);

-- The guarded UPDATE in Flask handles stale actions. This trigger also protects
-- the sequence when a status is changed directly in SQLite.
CREATE TRIGGER IF NOT EXISTS tickets_forward_only
BEFORE UPDATE OF status ON tickets
WHEN NEW.status <> OLD.status
    AND NOT (
        (OLD.status = 'open' AND NEW.status = 'in_progress')
        OR (OLD.status = 'in_progress' AND NEW.status = 'closed')
    )
BEGIN
    SELECT RAISE(ABORT, 'A ticket can move forward by one stage only.');
END;

INSERT INTO categories (name, handler)
VALUES
    ('Maintenance', 'Facilities Team'),
    ('Wi-Fi & IT', 'IT Helpdesk'),
    ('Housekeeping', 'Housekeeping Team'),
    ('Other', 'Hostel Office')
ON CONFLICT(name) DO NOTHING;

COMMIT;
