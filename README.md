# Hostel Deck

Streamlit classroom demo for Programming Lab I, Project 09. It uses the same SQLite scripts as the Flask submission. Each visitor starts with fictional tickets and can switch between student and warden from the app. The two-warden exercise runs the same guarded SQL update twice and shows the affected row counts.

## Run locally

Use Python 3.11 or later.

```sh
python -m pip install -r requirements.txt
python -m streamlit run streamlit_app.py
```

## Deploy on Streamlit Community Cloud

Make this folder the root of the GitHub repository. In Streamlit Community Cloud, select that repository and branch, then set the main file path to `streamlit_app.py`.

The hosted demo uses a fresh in-memory database for each visitor. Switching demo accounts within one visit keeps that visit's changes. The original Flask application and its database are in the Project 09 source ZIP.
