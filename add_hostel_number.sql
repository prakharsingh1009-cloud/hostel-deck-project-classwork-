-- Upgrade version 1 without guessing hostel numbers for existing tickets.
PRAGMA foreign_keys = ON;
BEGIN IMMEDIATE;

ALTER TABLE tickets ADD COLUMN hostel_no TEXT
    CONSTRAINT hostel_has_text CHECK (length(trim(hostel_no,
        char(9, 10, 11, 12, 13, 32, 133, 160, 5760, 8192, 8193, 8194,
             8195, 8196, 8197, 8198, 8199, 8200, 8201, 8202, 8232,
             8233, 8239, 8287, 12288))) > 0);

-- Old tickets can have NULL, but new tickets must give a hostel number.
CREATE TRIGGER tickets_require_hostel
BEFORE INSERT ON tickets
WHEN NEW.hostel_no IS NULL
BEGIN
    SELECT RAISE(ABORT, 'Enter your hostel number.');
END;

-- Keep the location once recorded. Older tickets can still be moved or closed.
CREATE TRIGGER tickets_keep_hostel
BEFORE UPDATE OF hostel_no ON tickets
WHEN OLD.hostel_no IS NOT NULL AND NEW.hostel_no IS NULL
BEGIN
    SELECT RAISE(ABORT, 'Enter your hostel number.');
END;

DROP VIEW v_desk_queue;
CREATE VIEW v_desk_queue AS
SELECT v.*, t.cat_id, t.student_id, t.resolution_note, u.display_name AS closed_by_name,
       t.hostel_no
FROM v_all_tickets AS v
JOIN tickets AS t ON t.ticket_id = v.ticket_id
LEFT JOIN users AS u ON u.user_id = t.closed_by;

PRAGMA user_version = 2;
COMMIT;
