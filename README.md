# Hostel Desk

**Programming Lab-I, Project 09**  
Complaint Ticket Desk · IIM Sambalpur

Hostel Desk gives students a ticket number for each complaint. Wardens can see the queue, assign responsibility through categories, and move each ticket through Open → In progress → Closed.

## Run locally

Extract the ZIP if you received one. Open a terminal in the project folder, then run these commands.

```powershell
python -m pip install -r requirements.txt
python app.py
```

Open [Hostel Desk](http://127.0.0.1:5000) in your browser. Keep the terminal running during the demo. Press `Ctrl+C` in the terminal to stop the server. The app runs locally and uses SQLite, which comes with Python.

The supplied `hostel_desk.sqlite3` already contains categories and fictional tickets for the demo. Your new tickets are saved in the same file. A fresh database starts with four categories and an empty queue. To test on a fresh database while preserving the supplied one, set `HOSTEL_DESK_DB` to a different SQLite path before starting Flask.

## Workspaces

| Workspace | Actions |
| --- | --- |
| Student | Raise a complaint with your name, room, category and description. Save the `HD-` ticket number. Look up that number to see the status and assigned handler. |
| Warden | Review and filter the full queue, advance tickets, add categories and handlers, and view counts by status and category. |

Use the workspace switch in the sidebar to move between the Student and Warden views. This switch simulates the two user classes in the lab and stores the active role in the Flask session. Student lookup exposes ticket status, category, handler and timing details. The warden queue contains the complaint text and student details.

## Three-minute demo

| Time | Show | What to explain |
| --- | --- | --- |
| 0:00–0:25 | Student workspace | “Phone complaints can get lost. Hostel Desk keeps a record and gives each student a number to track the request.” |
| 0:25–0:55 | Raise a complaint and note the number | Use Aarav Rao, room B-214, Maintenance, and “The ceiling fan stops after a few minutes.” Show the confirmation and point out the starting status, Open. |
| 0:55–1:45 | Switch to Warden and locate the new ticket | Advance the same ticket to In progress and then Closed. Tell the evaluator that each action moves one step. |
| 1:45–2:15 | Retry the closed ticket | Show the refusal and confirm that the ticket stays Closed. Explain that a duplicate submission with the old status also changes zero rows. |
| 2:15–2:45 | Open the summary | Show counts by status and category. Mention that SQL calculates them from the saved tickets. |
| 2:45–3:00 | Switch back to Student and track the ticket number | Show Closed in the student view. |

## How the status check works

The form sends the ticket ID and the status that was visible when the warden opened the page. Flask uses that expected status to choose the next allowed status. Closed is terminal. The SQL statement writes only when the expected status still matches the stored row.

```sql
UPDATE tickets
SET status = ?
WHERE ticket_id = ? AND status = ?;
```

The parameters are the next status, ticket ID and expected status. One updated row means success. If two wardens both submit Open, only the first update can change the row to In progress. The second request still expects Open, so it changes zero rows. Closing the ticket requires a fresh action with In progress as the expected status.

## Files

| File or folder | Purpose |
| --- | --- |
| `app.py` | Flask pages, form checks, status updates and summary queries |
| `schema.sql` | SQLite definitions for `categories` and `tickets` |
| `hostel_desk.sqlite3` | Ready-to-use database with fictional demo records |
| `templates/`, `static/` | HTML pages and interface assets |
| `requirements.txt` | Python dependency list |
| `Hostel_Desk_Project_09.pptx` | Evaluation presentation with the demo walkthrough |
| `Project_09_Milestone_Notes.docx` | Mission, decode table, schema, page plan and risky-action algorithm |

## Viva quick answers

- **Why use two tables?** A category stores its name and handler once. Tickets refer to it through `cat_id`, so many tickets can share one category.
- **How does the app handle a blank complaint?** It trims the description and rejects empty or whitespace-only input before saving.
- **Why does the category summary use a `LEFT JOIN`?** The join keeps each category in the result, including categories with zero tickets. `COUNT(ticket_id)` counts matching tickets.
- **What is ticket age?** For Open and In progress tickets, the app shows completed 24-hour periods since the ticket was raised.
