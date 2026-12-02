-- Apply once to the original schema, or after schema.sql on a fresh database.
PRAGMA foreign_keys = ON;
BEGIN IMMEDIATE;

CREATE TABLE users (
    user_id INTEGER PRIMARY KEY,
    username TEXT NOT NULL COLLATE NOCASE UNIQUE,
    display_name TEXT NOT NULL,
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL CHECK (role IN ('student', 'warden'))
);

-- Local demo accounts. These are salted password hashes for the README's demo password.
INSERT INTO users (username, display_name, password_hash, role) VALUES
    ('student', 'Riya Sen', 'pbkdf2:sha256:600000$10e3df613b19f2d5$fb9dc55ca273526e61e8c59c044a9c2a9e09e9c385ea2486f38d693bc3641039', 'student'),
    ('student2', 'Aarav Mehta', 'pbkdf2:sha256:600000$ebe0875b828cb19e$81b39c82189484e17ba02da1886e499bbe2e2f0b446719edf3ff8019b2878596', 'student'),
    ('warden1', 'Warden One', 'pbkdf2:sha256:600000$02c4353300d5c235$cbf960abb408ab3a6e357989e4af983402a3acd72eb4150ef70a218e8309c045', 'warden'),
    ('warden2', 'Warden Two', 'pbkdf2:sha256:600000$e569d09016b0ba48$eaf5df9477d2eac15180b32e174e61ccc128beca2966fa56842c60422a8cbdd8', 'warden');

-- Original tickets had no account owner or closure details. Keep their existing data.
ALTER TABLE tickets ADD COLUMN student_id INTEGER REFERENCES users(user_id);
ALTER TABLE tickets ADD COLUMN resolution_note TEXT
    CHECK (resolution_note IS NULL OR status = 'Closed');
ALTER TABLE tickets ADD COLUMN closed_by INTEGER REFERENCES users(user_id)
    CHECK (closed_by IS NULL OR status = 'Closed');

-- A new closure needs a nonblank note and the ID of a warden.
CREATE TRIGGER tickets_require_resolution
BEFORE UPDATE OF status ON tickets
WHEN OLD.status = 'In progress' AND NEW.status = 'Closed'
BEGIN
    SELECT RAISE(ABORT, 'Enter a resolution note before closing this ticket.')
    WHERE COALESCE(length(trim(NEW.resolution_note,
        char(9, 10, 11, 12, 13, 32, 133, 160, 5760, 8192, 8193, 8194,
             8195, 8196, 8197, 8198, 8199, 8200, 8201, 8202, 8232,
             8233, 8239, 8287, 12288))), 0) = 0;

    SELECT RAISE(ABORT, 'Only a warden can close a ticket.')
    WHERE NOT EXISTS (
        SELECT 1 FROM users WHERE user_id = NEW.closed_by AND role = 'warden'
    );
END;

-- Keep closure details tied to the status change. The column checks reject
-- details on non-Closed rows, and the original trigger guards status changes.
CREATE TRIGGER tickets_protect_resolution
BEFORE UPDATE OF resolution_note, closed_by ON tickets
WHEN (NEW.resolution_note IS NOT OLD.resolution_note OR NEW.closed_by IS NOT OLD.closed_by)
     AND NEW.status IS OLD.status
BEGIN
    SELECT RAISE(ABORT, 'This ticket is already Closed and cannot be changed.')
    WHERE OLD.status = 'Closed';

    SELECT RAISE(ABORT, 'Resolution details are saved when the ticket closes.');
END;

CREATE VIEW v_desk_queue AS
SELECT v.*, t.cat_id, t.student_id, t.resolution_note, u.display_name AS closed_by_name
FROM v_all_tickets AS v
JOIN tickets AS t ON t.ticket_id = v.ticket_id
LEFT JOIN users AS u ON u.user_id = t.closed_by;

PRAGMA user_version = 1;
COMMIT;
