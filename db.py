import contextvars
import sqlite3
from pathlib import Path

import pandas as pd

DEFAULT_DB_PATH = Path(__file__).parent / "data" / "timesheet.db"

MONTH_NAMES = [
    "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December",
]

# contextvars, not a plain module global: Streamlit serves concurrent sessions
# in the same process, and each session's script run gets its own context, so
# switching databases for one session (e.g. demo mode) can never leak into
# another session running at the same time.
_db_path_var = contextvars.ContextVar("db_path", default=DEFAULT_DB_PATH)


def set_db_path(path) -> None:
    _db_path_var.set(Path(path))


def get_db_path() -> Path:
    return _db_path_var.get()


def get_connection():
    conn = sqlite3.connect(get_db_path())
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db():
    get_db_path().parent.mkdir(exist_ok=True)
    with get_connection() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS employees (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                is_active INTEGER NOT NULL DEFAULT 1
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS work_hours (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                employee_id INTEGER NOT NULL REFERENCES employees(id),
                year INTEGER NOT NULL,
                month INTEGER NOT NULL,
                hours REAL NOT NULL,
                UNIQUE(employee_id, year, month)
            )
        """)


def add_employee(name: str) -> None:
    with get_connection() as conn:
        conn.execute("INSERT INTO employees (name) VALUES (?)", (name.strip(),))


def get_or_create_employee(name: str) -> int:
    name = name.strip()
    existing = list_employees()
    match = existing.loc[existing.name == name]
    if not match.empty:
        return int(match.iloc[0].id)
    add_employee(name)
    return int(list_employees().loc[lambda d: d.name == name].iloc[0].id)


_RETIRED_DEMO_NAMES = {"Alex Demo", "Sam Example", "Jordan Sample"}


def seed_demo_data() -> None:
    """Populate a handful of obviously-fake employees and hours, but only if the
    database is completely empty (so this never touches a database that already
    has real data in it). Also removes employees from a previous, now-retired
    round of demo names, so a demo deploy can pick up renamed demo data."""
    with get_connection() as conn:
        rows = conn.execute("SELECT id, name FROM employees").fetchall()
    for employee_id, name in rows:
        if name in _RETIRED_DEMO_NAMES:
            with get_connection() as conn:
                conn.execute("DELETE FROM work_hours WHERE employee_id = ?", (employee_id,))
                conn.execute("DELETE FROM employees WHERE id = ?", (employee_id,))

    if not list_employees().empty:
        return
    demo_employees = {
        "Wolfgang Falafel": {(2026, 6): 152.0, (2026, 7): 148.5},
        "Gundula Shakshuka": {(2026, 6): 160.0, (2026, 7): 155.25},
        "Bernd Humus": {(2026, 6): 140.5, (2026, 7): 162.0},
    }
    for name, hours_by_period in demo_employees.items():
        add_employee(name)
        emp = list_employees()
        employee_id = int(emp.loc[emp.name == name, "id"].iloc[0])
        for (year, month), hours in hours_by_period.items():
            upsert_hours(employee_id, year, month, hours)


def list_employees(active_only: bool = False) -> pd.DataFrame:
    query = "SELECT id, name, is_active FROM employees"
    if active_only:
        query += " WHERE is_active = 1"
    query += " ORDER BY name"
    with get_connection() as conn:
        return pd.read_sql_query(query, conn)


def set_employee_active(employee_id: int, active: bool) -> None:
    with get_connection() as conn:
        conn.execute(
            "UPDATE employees SET is_active = ? WHERE id = ?",
            (1 if active else 0, employee_id),
        )


def employee_has_hours(employee_id: int) -> bool:
    with get_connection() as conn:
        cur = conn.execute(
            "SELECT COUNT(*) FROM work_hours WHERE employee_id = ?", (employee_id,)
        )
        return cur.fetchone()[0] > 0


def delete_employee(employee_id: int) -> bool:
    """Hard-delete an employee. Refuses if they have recorded hours."""
    if employee_has_hours(employee_id):
        return False
    with get_connection() as conn:
        conn.execute("DELETE FROM employees WHERE id = ?", (employee_id,))


def force_delete_employee(employee_id: int) -> None:
    """Hard-delete an employee and all of their hours, regardless of history."""
    with get_connection() as conn:
        conn.execute("DELETE FROM work_hours WHERE employee_id = ?", (employee_id,))
        conn.execute("DELETE FROM employees WHERE id = ?", (employee_id,))
    return True


def upsert_hours(employee_id: int, year: int, month: int, hours: float) -> None:
    with get_connection() as conn:
        conn.execute("""
            INSERT INTO work_hours (employee_id, year, month, hours)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(employee_id, year, month)
            DO UPDATE SET hours = excluded.hours
        """, (employee_id, year, month, hours))


def get_all_hours() -> pd.DataFrame:
    query = """
        SELECT e.name AS employee, w.year, w.month, w.hours
        FROM work_hours w
        JOIN employees e ON e.id = w.employee_id
        ORDER BY e.name, w.year, w.month
    """
    with get_connection() as conn:
        return pd.read_sql_query(query, conn)


def get_hours_for_month(year: int, month: int) -> pd.DataFrame:
    query = """
        SELECT e.name AS employee, w.hours
        FROM work_hours w
        JOIN employees e ON e.id = w.employee_id
        WHERE w.year = ? AND w.month = ?
        ORDER BY e.name
    """
    with get_connection() as conn:
        return pd.read_sql_query(query, conn, params=(year, month))


def get_hours_for_employee(employee_id: int, periods=None) -> pd.DataFrame:
    """periods: optional list of (year, month) tuples to filter to."""
    query = """
        SELECT w.year, w.month, w.hours
        FROM work_hours w
        WHERE w.employee_id = ?
        ORDER BY w.year, w.month
    """
    with get_connection() as conn:
        df = pd.read_sql_query(query, conn, params=(employee_id,))
    if periods:
        wanted = set(periods)
        df = df[df.apply(lambda r: (int(r.year), int(r.month)) in wanted, axis=1)]
    return df


def get_available_periods_for_employee(employee_id: int):
    with get_connection() as conn:
        cur = conn.execute(
            "SELECT DISTINCT year, month FROM work_hours WHERE employee_id = ? ORDER BY year, month",
            (employee_id,),
        )
        return cur.fetchall()
