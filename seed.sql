PRAGMA foreign_keys = ON;
BEGIN;

-- Fictional demo data. Laundry is intentionally left at zero tickets.
INSERT INTO categories (cat_id, name, handler) VALUES
    (1, 'Maintenance', 'Facilities Team'),
    (2, 'Wi-Fi', 'IT Helpdesk'),
    (3, 'Laundry', 'Hostel Office');

-- Use the demo accounts created by upgrade.sql.
WITH samples(ticket_id, cat_id, username, hostel_no, room_no, description, raised_at) AS (VALUES
    (1, 1, 'student', '1', 'A-204', 'The ceiling fan stops after a few minutes.', datetime('now', '-2 days')),
    (2, 2, 'student2', '2', 'B-112', 'The Wi-Fi disconnects every evening.', datetime('now', '-1 day')),
    (3, 1, 'student', '1', 'A-310', 'The bathroom tap is leaking.', datetime('now', '-4 days')),
    (4, 1, 'student2', '2', 'B-105', 'The corridor light has stopped working.', CURRENT_TIMESTAMP)
)
INSERT INTO tickets (ticket_id, cat_id, student_name, hostel_no, room_no, description, raised_at, student_id)
SELECT s.ticket_id, s.cat_id, u.display_name, s.hostel_no, s.room_no, s.description, s.raised_at, u.user_id
FROM samples AS s JOIN users AS u ON u.username = s.username;

-- Give the queue examples of each stage using the same rules as the app.
UPDATE tickets SET status = 'In progress' WHERE ticket_id IN (2, 3);
UPDATE tickets
SET status = 'Closed', resolution_note = 'Replaced the tap washer.',
    closed_by = (SELECT user_id FROM users WHERE username = 'warden1')
WHERE ticket_id = 3;

COMMIT;
