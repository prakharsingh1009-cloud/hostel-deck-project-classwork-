-- 1. list_categories
-- Fill the student form's category dropdown.
SELECT cat_id, name, handler FROM categories ORDER BY name;

-- 2. add_category
-- Parameters: category name, handler. Return the new row in this statement.
-- Trim whitespace and let NOT NULL reject fields left empty after trimming.
WITH whitespace(chars) AS (VALUES (char(9, 10, 11, 12, 13, 32, 133, 160, 5760,
    8192, 8193, 8194, 8195, 8196, 8197, 8198, 8199, 8200, 8201, 8202, 8232,
    8233, 8239, 8287, 12288)))
INSERT INTO categories (name, handler)
SELECT NULLIF(trim(?, chars), ''), NULLIF(trim(?, chars), '') FROM whitespace
RETURNING cat_id, name, handler;

-- 3. raise_ticket
-- Parameters: category ID, account name, hostel number, room number, description, account ID.
-- The description goes straight to the schema's CHECK constraints.
WITH whitespace(chars) AS (VALUES (char(9, 10, 11, 12, 13, 32, 133, 160, 5760,
    8192, 8193, 8194, 8195, 8196, 8197, 8198, 8199, 8200, 8201, 8202, 8232,
    8233, 8239, 8287, 12288)))
INSERT INTO tickets (cat_id, student_name, hostel_no, room_no, description, student_id)
SELECT ?, NULLIF(trim(?, chars), ''), NULLIF(trim(?, chars), ''),
       NULLIF(trim(?, chars), ''), ?, ? FROM whitespace
RETURNING ticket_id;

-- 4. find_ticket
-- Parameters: ticket ID and the signed-in student's account ID.
SELECT ticket_id, hostel_no, room_no, category, handler, status, raised_at, closed_at,
       resolution_note, closed_by_name
FROM v_desk_queue WHERE ticket_id = ? AND student_id = ?;

-- 5. list_tickets
-- Empty status and category filters include every value.
WITH filters(status, cat_id, sort_order) AS (VALUES (?, ?, ?))
SELECT q.* FROM v_desk_queue AS q CROSS JOIN filters AS f
WHERE (f.status = '' OR q.status = f.status)
  AND (f.cat_id = '' OR q.cat_id = f.cat_id)
ORDER BY CASE WHEN f.sort_order = 'oldest' THEN q.days_open END DESC,
         CASE WHEN f.sort_order = 'oldest' THEN q.raised_at END ASC,
         q.raised_at DESC, q.ticket_id DESC;

-- 6. move_ticket
-- The guarded update saves status and resolution details together if the row still matches.
UPDATE tickets
SET status = ?,
    resolution_note = CASE WHEN ? = 'Closed' THEN NULLIF(trim(?), '') END,
    closed_by = CASE WHEN ? = 'Closed' THEN ? END
WHERE ticket_id = ? AND status = ?;

-- 7. status_summary
-- Use the view that includes all three stages, even when empty.
SELECT status, ticket_count FROM v_status_summary;

-- 8. category_summary
-- Use the view that includes categories without any complaints.
SELECT category, ticket_count FROM v_category_summary ORDER BY category;

-- 9. authenticate_user
-- Fetch one account by username. Flask verifies the password against the stored hash.
SELECT user_id, username, display_name, password_hash, role
FROM users WHERE username = ?;

-- 10. list_my_tickets
-- The signed-in student ID comes from the session, not from the URL.
SELECT ticket_id, status, category, hostel_no, room_no, description, raised_at
FROM v_desk_queue WHERE student_id = ?
ORDER BY raised_at DESC, ticket_id DESC LIMIT 10;
