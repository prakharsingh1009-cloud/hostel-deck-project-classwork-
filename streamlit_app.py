"""Public classroom demo using the same SQL rules as the Flask submission."""

from pathlib import Path
import re
import sqlite3

import streamlit as st


ROOT = Path(__file__).resolve().parent
PARTS = re.split(r"^-- \d+\. (\w+)\n", (ROOT / "queries.sql").read_text(encoding="utf-8"), flags=re.M)
QUERIES = dict(zip(PARTS[1::2], PARTS[2::2]))
STATUSES = ("Open", "In progress", "Closed")
STALE = "This ticket was already updated by someone else. Refresh to see the latest status."


def new_demo_database():
    # Each visitor starts with their own sample data. The public app reads no local desk.db.
    db = sqlite3.connect(":memory:", check_same_thread=False)
    db.row_factory = sqlite3.Row
    for filename in ("schema.sql", "upgrade.sql", "add_hostel_number.sql", "seed.sql"):
        db.executescript((ROOT / filename).read_text(encoding="utf-8"))
    return db


def rows(db, name, *values):
    return [dict(row) for row in db.execute(QUERIES[name], values)]


def advance(db, ticket_id, expected, next_status, note, warden_id):
    db.execute(QUERIES["move_ticket"], (
        next_status, next_status, note, next_status, warden_id, ticket_id, expected
    ))
    return db.execute("SELECT changes()").fetchone()[0]


def show_ticket(ticket):
    st.markdown(f"**Ticket #{ticket['ticket_id']}** · {ticket['status']}")
    st.text(f"{ticket['category']} · Hostel {ticket['hostel_no']} · Room {ticket['room_no']}")
    st.text(f"Assigned to {ticket['handler']}")
    if ticket["resolution_note"]:
        st.text(f"Resolution by {ticket['closed_by_name']}: {ticket['resolution_note']}")


def student_desk(db, user):
    new, track = st.tabs(["New request", "Track a ticket"])
    categories = {row["cat_id"]: row["name"] for row in rows(db, "list_categories")}
    with new:
        with st.form("request", clear_on_submit=True):
            left, right = st.columns(2)
            hostel = left.text_input("Hostel number", placeholder="02", max_chars=20)
            room = right.text_input("Room number", placeholder="B-208", max_chars=20)
            category = st.selectbox("Category", categories, format_func=categories.get)
            description = st.text_area("Description", placeholder="The ceiling fan will not turn on.", max_chars=500)
            submitted = st.form_submit_button("Submit complaint", type="primary")
        if submitted:
            try:
                with db:
                    ticket = rows(
                        db, "raise_ticket", category, user["display_name"], hostel,
                        room, description, user["user_id"]
                    )[0]["ticket_id"]
                st.success(f"Complaint submitted. Your ticket number is #{ticket}.")
            except sqlite3.IntegrityError as error:
                st.error(str(error))
    with track:
        with st.form("lookup"):
            number = st.number_input("Ticket number", min_value=1, max_value=1_000_000, step=1)
            lookup = st.form_submit_button("Find ticket")
        if lookup:
            owned = rows(db, "find_ticket", number, user["user_id"])
            if owned:
                show_ticket(owned[0])
            else:
                st.info("No ticket with that number was found in this student account.")
        st.subheader("My recent requests")
        mine = rows(db, "list_my_tickets", user["user_id"])
        if mine:
            st.dataframe([{
                "Ticket": t["ticket_id"], "Category": t["category"], "Status": t["status"],
                "Hostel": t["hostel_no"], "Room": t["room_no"], "Description": t["description"]
            } for t in mine], hide_index=True)
        else:
            st.caption("No requests yet.")


def warden_desk(db, user):
    with st.expander("Add a category"):
        with st.form("add_category", clear_on_submit=True):
            left, right = st.columns(2)
            name = left.text_input("Category name", max_chars=60)
            handler = right.text_input("Handler", max_chars=60)
            add = st.form_submit_button("Add category")
        if add:
            try:
                with db:
                    rows(db, "add_category", name, handler)
                st.success("Category added.")
            except sqlite3.IntegrityError as error:
                st.error(str(error))

    categories = {"": "All categories"}
    categories.update({row["cat_id"]: row["name"] for row in rows(db, "list_categories")})
    filters = st.columns(3)
    status = filters[0].selectbox("Status", ("", *STATUSES), format_func=lambda value: value or "All statuses")
    category = filters[1].selectbox("Category", categories, format_func=categories.get)
    sorts = {"newest": "Newest first", "oldest": "Most days open"}
    order = filters[2].selectbox("Sort", sorts, format_func=sorts.get)

    if message := st.session_state.pop("warden_message", None):
        st.success(message)
    tickets = rows(db, "list_tickets", status, category, order)
    if not tickets:
        st.info("No tickets match these filters.")
    for ticket in tickets:
        number, expected = ticket["ticket_id"], ticket["status"]
        with st.expander(f"#{number} · {expected} · {ticket['category']} · Room {ticket['room_no']}"):
            show_ticket(ticket)
            st.text(f"{ticket['student_name']} · {ticket['days_open']} days open")
            st.text(ticket["description"])
            if expected != "Closed":
                closing = expected == "In progress"
                next_status = "Closed" if closing else "In progress"
                # The form key includes the status used to render the button.
                with st.form(f"move-{number}-{expected}"):
                    note = st.text_area("Resolution note", max_chars=500) if closing else None
                    move = st.form_submit_button("Close ticket" if closing else "Start work", type="primary")
                if move:
                    try:
                        with db:
                            changed = advance(db, number, expected, next_status, note, user["user_id"])
                    except sqlite3.IntegrityError as error:
                        st.error(str(error))
                    else:
                        if changed:
                            st.session_state.warden_message = f"Ticket #{number} is now {next_status}."
                            st.rerun()
                        st.warning(STALE)


def summary(db):
    columns = st.columns(3)
    for column, item in zip(columns, rows(db, "status_summary")):
        column.metric(item["status"], item["ticket_count"])
    st.subheader("Tickets by category")
    st.dataframe([{"Category": row["category"], "Tickets": row["ticket_count"]}
                  for row in rows(db, "category_summary")], hide_index=True)


def two_warden_demo():
    st.subheader("What happens when two wardens click?")
    st.write("Both wardens see that ticket #1 is Open. Both try to start work using the same status they saw.")
    if st.button("Run the two-warden demo", type="primary"):
        # Use the same UPDATE twice on a separate copy so the exercise can be repeated.
        db = new_demo_database()
        try:
            first, second = [
                advance(db, 1, "Open", "In progress", None, rows(db, "authenticate_user", w)[0]["user_id"])
                for w in ("warden1", "warden2")
            ]
            status = db.execute("SELECT status FROM tickets WHERE ticket_id = ?", (1,)).fetchone()["status"]
        finally:
            db.close()
        left, right = st.columns(2)
        left.metric("Warden 1 · rows changed", first)
        right.metric("Warden 2 · rows changed", second)
        st.warning(STALE)
        st.success(f"Final ticket status: {status}")


def main():
    st.set_page_config(page_title="Hostel Deck · Project 09", page_icon="🏠", layout="wide")
    st.caption("PROGRAMMING LAB I · PROJECT 09")
    st.title("Hostel Deck")
    st.caption("Classroom demo. Use fictional details only. Changes reset when a new browser session starts.")

    if "demo_db" not in st.session_state:
        st.session_state.demo_db = new_demo_database()
    db = st.session_state.demo_db
    if "demo_user" not in st.session_state:
        photo, login = st.columns((1, 2), gap="large")
        photo.image(str(ROOT / "kaveri-hostel.jpg"), caption="Kaveri hostel", width=260)
        with login:
            st.header("Complaint Ticket Desk")
            st.write("Try reporting a problem as a student or managing requests as a warden.")
            options = {"student": "Student", "warden1": "Warden One", "warden2": "Warden Two"}
            account = st.selectbox("Demo account", options, format_func=options.get)
            if st.button("Enter demo desk", type="primary"):
                st.session_state.demo_user = rows(db, "authenticate_user", account)[0]
                st.rerun()
            st.divider()
            two_warden_demo()
        return

    user = st.session_state.demo_user
    signed_in, action = st.columns((4, 1))
    signed_in.subheader("Student desk" if user["role"] == "student" else "Warden desk")
    signed_in.caption(f"Signed in as {user['display_name']}")
    if action.button("Switch demo account"):
        del st.session_state.demo_user
        st.rerun()

    desk, totals, exercise = st.tabs(["Desk", "Summary", "Two-warden demo"])
    with desk:
        if user["role"] == "student":
            student_desk(db, user)
        else:
            warden_desk(db, user)
    with totals:
        summary(db)
    with exercise:
        two_warden_demo()


if __name__ == "__main__":
    main()
