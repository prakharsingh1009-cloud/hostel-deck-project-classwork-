-- SQLite enables foreign keys per connection. Run this before any transaction.
PRAGMA foreign_keys = ON;

CREATE TABLE categories (
    cat_id INTEGER PRIMARY KEY,
    -- Each category has a unique name and a handler for its tickets.
    name TEXT UNIQUE NOT NULL,
    handler TEXT NOT NULL
);

CREATE TABLE tickets (
    ticket_id INTEGER PRIMARY KEY,
    -- Every ticket must reference an existing category.
    cat_id INTEGER NOT NULL REFERENCES categories(cat_id),
    student_name TEXT NOT NULL,
    room_no TEXT NOT NULL,
    -- Reject empty descriptions, including ordinary spaces.
    description TEXT NOT NULL
        CONSTRAINT description_has_text CHECK (length(trim(description)) > 0)
        -- SQLite trim() strips spaces by default. Also reject other whitespace.
        CONSTRAINT description_has_visible_text CHECK (length(trim(description,
            char(9, 10, 11, 12, 13, 32, 133, 160, 5760, 8192, 8193, 8194,
                 8195, 8196, 8197, 8198, 8199, 8200, 8201, 8202, 8232,
                 8233, 8239, 8287, 12288))) > 0),
    -- Only these three stages are valid. A new complaint defaults to Open.
    status TEXT NOT NULL DEFAULT 'Open'
        CHECK (status IN ('Open', 'In progress', 'Closed')),
    -- SQLite stores these timestamps in UTC.
    raised_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    closed_at TEXT
        -- Only a Closed ticket can have a closing timestamp.
        CHECK (closed_at IS NULL OR status = 'Closed')
);

-- Prevent an explicit INSERT from bypassing the first stage.
CREATE TRIGGER tickets_start_open
BEFORE INSERT ON tickets
WHEN NEW.status <> 'Open'
BEGIN
    SELECT RAISE(ABORT, 'A new ticket must start Open.');
END;

-- Reject skips, backward moves and any attempt to set a Closed ticket's status.
CREATE TRIGGER tickets_forward_only
BEFORE UPDATE OF status ON tickets
BEGIN
    SELECT RAISE(ABORT, 'This ticket is already Closed and cannot be changed.')
    WHERE OLD.status = 'Closed';

    SELECT RAISE(ABORT, 'A ticket can only move from Open to In progress, or from In progress to Closed.')
    WHERE NOT ((OLD.status = 'Open' AND NEW.status IS 'In progress')
            OR (OLD.status = 'In progress' AND NEW.status IS 'Closed'));
END;

-- Stamp a ticket once it becomes Closed. Updating closed_at leaves status alone.
CREATE TRIGGER tickets_stamp_close
AFTER UPDATE OF status ON tickets
WHEN NEW.status = 'Closed'
BEGIN
    UPDATE tickets SET closed_at = CURRENT_TIMESTAMP WHERE ticket_id = NEW.ticket_id;
END;

-- Preserve the closing time. The first stamp from the close trigger is allowed.
CREATE TRIGGER tickets_protect_close_time
BEFORE UPDATE OF closed_at ON tickets
WHEN NOT (OLD.status = 'Closed' AND OLD.closed_at IS NULL
          AND NEW.closed_at IS CURRENT_TIMESTAMP)
BEGIN
    SELECT RAISE(ABORT, 'The closing time is set automatically when a ticket closes.');
END;

-- A Closed ticket's age stops increasing on the day it was closed.
CREATE VIEW v_all_tickets AS
SELECT t.ticket_id, t.student_name, t.room_no, t.description, t.status,
       t.raised_at, t.closed_at, c.name AS category, c.handler,
       CAST(julianday(COALESCE(t.closed_at, CURRENT_TIMESTAMP))
            - julianday(t.raised_at) AS INTEGER) AS days_open,
       CASE t.status
           WHEN 'Open' THEN 'In progress'
           WHEN 'In progress' THEN 'Closed'
           ELSE 'Closed'
       END AS next_status
FROM tickets AS t
JOIN categories AS c ON c.cat_id = t.cat_id;

-- Start with all three statuses so statuses with zero tickets still appear.
CREATE VIEW v_status_summary AS
WITH statuses(status, stage) AS (VALUES ('Open', 1), ('In progress', 2), ('Closed', 3))
SELECT s.status, COUNT(t.ticket_id) AS ticket_count
FROM statuses AS s
LEFT JOIN tickets AS t ON t.status = s.status
GROUP BY s.status
ORDER BY s.stage;

-- Count matched ticket IDs so categories with no tickets show zero.
CREATE VIEW v_category_summary AS
SELECT c.name AS category, COUNT(t.ticket_id) AS ticket_count
FROM categories AS c
LEFT JOIN tickets AS t ON t.cat_id = c.cat_id
GROUP BY c.cat_id;
