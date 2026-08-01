# Employee Timesheet

A small local app for recording employee working hours per month, built with
[Streamlit](https://streamlit.io/) and SQLite.

## Features

- Add / remove employees (removing keeps their history unless they have no hours logged, in which case it can be a permanent delete)
- Enter working hours for an employee for a specific month and year
- View all employees and their recorded hours in one table
- Export all employees' hours for a given month as Excel or PDF
- Export a single employee's full history (or selected months) as Excel or PDF

## Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Run

```bash
streamlit run app.py
```

This opens the app at `http://localhost:8501`. Data is stored locally in
`data/timesheet.db`, which is created automatically on first run and is not
committed to git.
