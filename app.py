"""Hostel Desk, the Programming Lab-I complaint ticket desk."""

import os
from pathlib import Path
import re
import secrets
import sqlite3

from flask import (
    Flask, abort, flash, g, redirect, render_template, request, session, url_for,
)


PROJECT_DIR = Path(__file__).resolve().parent
STATUS_LABELS = {"open": "Open", "in_progress": "In progress", "closed": "Closed"}
NEXT_STATUS = {"open": "in_progress", "in_progress": "closed"}
WARDEN_ENDPOINTS = {"warden_queue", "warden_categories", "warden_summary", "advance_ticket"}
STUDENT_ENDPOINTS = {"student_home", "raise_ticket", "track_ticket"}
TICKET_FIELDS = {
    "student_name": ("your name", 72),
    "room_no": ("your room number", 24),
    "description": ("a description", 1000),
}
CATEGORY_FIELDS = {
    "name": ("a category name", 48),
    "handler": ("a handler name", 72),
}

# Store timestamps in UTC and display campus time. Ticket age is complete days
# since raising for active tickets. Closed tickets have no current open age.
TICKET_DETAILS = """
    SELECT t.ticket_id, t.cat_id, t.status,
           datetime(t.raised_at, '+05:30') AS raised_at,
           c.name AS category_name, c.handler,
           CASE WHEN t.status <> 'closed'
                THEN MAX(0, CAST(julianday('now') - julianday(t.raised_at) AS INTEGER))
           END AS open_days
"""
TICKET_CATEGORIES = """
    FROM tickets AS t
    JOIN categories AS c ON c.cat_id = t.cat_id
"""

app = Flask(__name__)
app.config.update(
    DATABASE=os.environ.get("HOSTEL_DESK_DB") or PROJECT_DIR / "hostel_desk.sqlite3",
    SECRET_KEY=os.environ.get("HOSTEL_DESK_SECRET") or secrets.token_hex(32),
    MAX_CONTENT_LENGTH=64 * 1024,
    SESSION_COOKIE_SAMESITE="Lax",
)


def get_db():
    """Give each request its own SQLite connection."""
    if "db" not in g:
        g.db = sqlite3.connect(app.config["DATABASE"], timeout=5)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


@app.teardown_appcontext
def close_db(_error):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def initialize_database():
    """Create missing tables and seed default categories without replacing data."""
    with app.app_context():
        get_db().executescript((PROJECT_DIR / "schema.sql").read_text(encoding="utf-8"))


def current_role():
    return session.get("role", "student")


def csrf_token():
    if "csrf_token" not in session:
        session["csrf_token"] = secrets.token_urlsafe(32)
    return session["csrf_token"]


@app.template_filter()
def ticket_number(ticket_id):
    return f"HD-{ticket_id:04d}"


@app.context_processor
def common_template_context():
    return {
        "current_role": current_role(),
        "STATUS_LABELS": STATUS_LABELS,
        "csrf_token": csrf_token,
        "ticket_number": ticket_number,
    }


@app.before_request
def validate_request():
    if request.method == "POST":
        submitted = request.form.get("csrf_token", "").encode("utf-8")
        stored = session.get("csrf_token", "").encode("utf-8")
        if not stored or not secrets.compare_digest(stored, submitted):
            abort(400)

    if request.endpoint in WARDEN_ENDPOINTS and current_role() != "warden":
        if request.method == "POST":
            abort(403)
        flash("Switch to the Warden workspace to open that page.", "info")
        return redirect(url_for("student_home"))

    if request.endpoint in STUDENT_ENDPOINTS and current_role() != "student":
        if request.method == "POST":
            abort(403)
        return redirect(url_for("warden_queue"))

    return None


def positive_id(value):
    """Read IDs that fit SQLite's signed 64-bit integer range."""
    if not re.fullmatch(r"[0-9]{1,19}", value):
        return None
    number = int(value)
    return number if 0 < number <= 2**63 - 1 else None


def read_form(field_definitions):
    values = {field: request.form.get(field, "").strip() for field in field_definitions}
    errors = {}
    for field, (label, limit) in field_definitions.items():
        value = values[field]
        if not value:
            errors[field] = f"Enter {label}."
        elif len(value) > limit:
            errors[field] = f"Use {limit} characters or fewer."
        elif "\x00" in value:
            errors[field] = "Remove the unsupported character and try again."
    return values, errors


def get_categories():
    return get_db().execute(
        "SELECT cat_id, name, handler FROM categories ORDER BY cat_id"
    ).fetchall()


def get_status_counts():
    counts = dict.fromkeys(STATUS_LABELS, 0)
    rows = get_db().execute(
        "SELECT status, COUNT(*) AS ticket_count FROM tickets GROUP BY status"
    )
    counts.update({row["status"]: row["ticket_count"] for row in rows})
    return counts


@app.get("/")
def student_home():
    return render_template(
        "student_home.html", categories=get_categories(), status_counts=get_status_counts()
    )


@app.route("/raise", methods=["GET", "POST"])
def raise_ticket():
    categories = get_categories()
    form = {field: "" for field in TICKET_FIELDS}
    form["cat_id"] = ""
    errors = {}
    if request.method == "POST":
        form, errors = read_form(TICKET_FIELDS)
        form["cat_id"] = request.form.get("cat_id", "").strip()
        cat_id = positive_id(form["cat_id"])
        if all(category["cat_id"] != cat_id for category in categories):
            errors["cat_id"] = "Choose a category from the list."
        if not errors:
            db = get_db()
            with db:
                saved = db.execute(
                    """
                    INSERT INTO tickets (cat_id, student_name, room_no, description)
                    VALUES (?, ?, ?, ?)
                    """,
                    (cat_id, form["student_name"], form["room_no"], form["description"]),
                )
            session["just_raised_ticket"] = saved.lastrowid
            return redirect(url_for("track_ticket", number=ticket_number(saved.lastrowid)))
    return render_template("raise.html", categories=categories, form=form, errors=errors)


@app.get("/track")
def track_ticket():
    number = request.args.get("number", "").strip()
    ticket = None
    error = None
    raised = False
    if "number" in request.args:
        ticket_id = positive_id(number.upper().removeprefix("HD-"))
        if ticket_id is None:
            error = "Enter a ticket number such as HD-0001."
        else:
            # Student lookup needs the timeline and handler only.
            ticket = get_db().execute(
                TICKET_DETAILS + TICKET_CATEGORIES + "WHERE t.ticket_id = ?",
                (ticket_id,),
            ).fetchone()
            if ticket is None:
                error = "We couldn't find that ticket. Check the number and try again."
            else:
                number = ticket_number(ticket_id)
                if session.get("just_raised_ticket") == ticket_id:
                    session.pop("just_raised_ticket")
                    raised = True
    return render_template("track.html", number=number, ticket=ticket, error=error, raised=raised)


@app.get("/warden")
def warden_queue():
    selected_status = request.args.get("status", "all")
    selected_ticket = positive_id(request.args.get("ticket", ""))
    if selected_status not in STATUS_LABELS:
        selected_status = "all"

    db = get_db()
    db.execute("BEGIN")  # Keep the queue and its counters on the same read snapshot.
    query = TICKET_DETAILS + ", t.student_name, t.room_no, t.description\n" + TICKET_CATEGORIES
    parameters = ()
    if selected_status != "all":
        query += "WHERE t.status = ? "
        parameters = (selected_status,)
    tickets = db.execute(query + "ORDER BY t.ticket_id DESC", parameters).fetchall()
    return render_template(
        "warden_queue.html",
        tickets=tickets,
        status_counts=get_status_counts(),
        selected_status=selected_status,
        selected_ticket=selected_ticket,
    )


@app.post("/warden/tickets/<int:ticket_id>/advance")
def advance_ticket(ticket_id):
    if not 0 < ticket_id <= 2**63 - 1:
        abort(404)

    expected_status = request.form.get("expected_status", "")
    next_status = NEXT_STATUS.get(expected_status)
    label = ticket_number(ticket_id)
    db = get_db()
    if next_status:
        # A stale form still posts its original status. After one request wins,
        # a duplicate matches zero rows even if the submissions arrive together.
        with db:
            changed = db.execute(
                "UPDATE tickets SET status = ? WHERE ticket_id = ? AND status = ?",
                (next_status, ticket_id, expected_status),
            ).rowcount
        if changed == 1:
            flash(f"{label} moved to {STATUS_LABELS[next_status]}.", "success")
            return redirect(url_for("warden_queue", ticket=ticket_id, _anchor=f"ticket-{ticket_id}"))

    row = db.execute("SELECT status FROM tickets WHERE ticket_id = ?", (ticket_id,)).fetchone()
    if row is None:
        flash(f"Ticket {label} could not be found.", "error")
        return redirect(url_for("warden_queue"))
    if row["status"] == "closed":
        flash(f"{label} is closed and cannot be reopened.", "error")
    elif expected_status not in STATUS_LABELS:
        flash("Choose the next action from the current ticket in the queue.", "error")
    else:
        flash(
            f"{label} is currently {STATUS_LABELS[row['status']]}. Review its current status before continuing.",
            "error",
        )
    return redirect(url_for("warden_queue", ticket=ticket_id, _anchor=f"ticket-{ticket_id}"))


@app.route("/warden/categories", methods=["GET", "POST"])
def warden_categories():
    form = {field: "" for field in CATEGORY_FIELDS}
    errors = {}
    if request.method == "POST":
        form, errors = read_form(CATEGORY_FIELDS)
        if not errors:
            db = get_db()
            with db:
                created = db.execute(
                    "INSERT INTO categories (name, handler) VALUES (?, ?) ON CONFLICT(name) DO NOTHING",
                    (form["name"], form["handler"]),
                ).rowcount
            if created == 1:
                flash(f"{form['name']} was added to the complaint categories.", "success")
                return redirect(url_for("warden_categories"))
            errors["name"] = "A category with that name already exists."
    return render_template("categories.html", categories=get_categories(), form=form, errors=errors)


@app.get("/warden/summary")
def warden_summary():
    db = get_db()
    db.execute("BEGIN")  # Count by status and category from the same point in time.
    category_counts = db.execute(
        """
        SELECT c.cat_id, c.name, c.handler, COUNT(t.ticket_id) AS ticket_count
        FROM categories AS c
        LEFT JOIN tickets AS t ON t.cat_id = c.cat_id
        GROUP BY c.cat_id, c.name, c.handler
        ORDER BY ticket_count DESC, c.name
        """
    ).fetchall()
    return render_template(
        "summary.html", status_counts=get_status_counts(), category_counts=category_counts
    )


@app.post("/workspace")
def switch_role():
    role = request.form.get("role")
    if role not in ("student", "warden"):
        flash("Choose the Student or Warden workspace.", "error")
        return redirect(url_for("student_home"))
    session["role"] = role
    return redirect(url_for("warden_queue" if role == "warden" else "student_home"))


def render_error(status_code, title, message):
    return render_template(
        "error.html", status_code=status_code, title=title, message=message
    ), status_code


@app.errorhandler(400)
@app.errorhandler(403)
@app.errorhandler(404)
@app.errorhandler(405)
@app.errorhandler(413)
def handle_http_error(error):
    messages = {
        400: ("Form needs a refresh", "Return to the workspace, reopen the form, and submit again."),
        403: ("Workspace access required", "Switch to the correct workspace and try again."),
        404: ("Page not found", "Return to your workspace to find the page you need."),
        405: ("Action unavailable", "Open this action from its button in the workspace."),
        413: ("Submission too large", "Shorten the form entry and try again."),
    }
    return render_error(error.code, *messages[error.code])


@app.errorhandler(sqlite3.OperationalError)
def handle_database_error(error):
    app.logger.error("SQLite operation failed: %s", error)
    return render_error(503, "Desk temporarily unavailable", "Wait a moment and try again.")


@app.errorhandler(500)
def handle_server_error(_error):
    return render_error(500, "Something went wrong", "Return to your workspace and try again.")


initialize_database()

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000)
