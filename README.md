# Employee Timesheet

A small local app for recording employee working hours per month, built with
[Streamlit](https://streamlit.io/) and SQLite.

**[Try the live demo](https://humus-stunden.streamlit.app/?demo=true)** , a fully
functional, seeded with fake employees, no password needed. Changes there
never affect any real data (see [Running one hosted app as both "real" and
"demo"](#running-one-hosted-app-as-both-real-and-demo) below).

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

## Read-only sharing

By default the app has no access control — running it locally with no
`secrets.toml` gives full edit access, same as always.

To share a **live, read-only** view (e.g. a deployed instance for someone
else to browse), set a secret:

```toml
EDIT_PASSWORD = "some-passphrase"
```

Once this is set, the app opens in read-only mode (All Records + both
Export pages only). Entering the correct password in the sidebar unlocks
the full app (Employees, Enter Hours, Import Hours) for that browser
session only — anyone without the password only ever sees the read-only
pages.

## Bulk-importing hours

The **Import Hours** page (editor-only) accepts an `.xlsx` file with a
`Personal` column (employee name) and a `Stunden` column (hours), plus a
year/month picker. Unrecognized names are created as new employees
automatically; blank hours are recorded as `0`. This is the safe way to
seed a fresh deploy with real data without ever committing it to git.

## Backup

Hosted platforms (e.g. Streamlit Community Cloud) don't guarantee the
local filesystem survives a reboot or redeploy — only what's in git does.
The **Backup** page (editor-only) lets you download the raw `.db` file
(for a true 1:1 restore by dropping it back into `data/`) or a plain
Excel copy of every employee and every hours record. Worth doing
periodically for any instance being used as a real source of truth.

## Demo data

Setting `SEED_DEMO_DATA = true` in secrets populates a few obviously-fake
employees (for showing the app off publicly) — but only if the database is
completely empty, so it never touches real data.

## Running one hosted app as both "real" and "demo"

Free hosting tiers often cap you to a single running app per account, so
rather than deploying twice, append `?demo=true` to the app's URL to get
a fully separate experience from the same deployment:

- Plain URL — your real database, password-gated as configured via
  `EDIT_PASSWORD`.
- URL with `?demo=true` — a completely separate `data/demo.db` file, no
  password required, auto-seeded with fake employees. Nothing done here
  ever touches the real data, and vice versa.

This is handled via `db.set_db_path()`, which uses a `contextvars`-based
context rather than a plain module global — necessary because Streamlit
serves multiple visitors' sessions concurrently in the same process, so a
shared global would let one visitor's mode leak into another's session.
