from datetime import date

import streamlit as st

import db
from db import MONTH_NAMES
import exports

st.set_page_config(page_title="Employee Timesheet", layout="wide")
db.init_db()
if st.secrets.get("SEED_DEMO_DATA", False):
    db.seed_demo_data()

PAGES = [
    "Employees",
    "Enter Hours",
    "All Records",
    "Export — Month (All Employees)",
    "Export — Employee History",
]

page = st.sidebar.radio("Navigate", PAGES)
st.title("Employee Working Hours")

# ---------------------------------------------------------------- Employees
if page == "Employees":
    st.header("Employees")

    with st.form("add_employee_form", clear_on_submit=True):
        name = st.text_input("New employee name")
        submitted = st.form_submit_button("Add employee")
        if submitted:
            if name.strip():
                db.add_employee(name)
                st.success(f"Added {name.strip()}")
            else:
                st.warning("Enter a name first.")

    employees = db.list_employees()
    if employees.empty:
        st.info("No employees yet — add one above.")
    else:
        st.subheader("All employees")
        show_df = employees.copy()
        show_df["is_active"] = show_df["is_active"].map({1: "Active", 0: "Removed"})
        st.dataframe(show_df.rename(columns={"name": "Name", "is_active": "Status"})[["Name", "Status"]],
                     use_container_width=True, hide_index=True)

        st.subheader("Remove an employee")
        target = st.selectbox(
            "Employee", employees["id"],
            format_func=lambda eid: employees.loc[employees.id == eid, "name"].iloc[0],
        )
        target_row = employees.loc[employees.id == target].iloc[0]
        has_hours = db.employee_has_hours(target)

        col1, col2 = st.columns(2)
        with col1:
            if target_row.is_active:
                if st.button("Deactivate (keep history)"):
                    db.set_employee_active(target, False)
                    st.rerun()
            else:
                if st.button("Reactivate"):
                    db.set_employee_active(target, True)
                    st.rerun()
        with col2:
            if has_hours:
                st.caption("Has recorded hours — can only be deactivated, not deleted.")
            else:
                if st.button("Delete permanently", type="secondary"):
                    db.delete_employee(target)
                    st.rerun()

# ---------------------------------------------------------------- Enter Hours
elif page == "Enter Hours":
    st.header("Enter Working Hours")

    active_employees = db.list_employees(active_only=True)
    if active_employees.empty:
        st.info("Add an active employee first (see the Employees page).")
    else:
        with st.form("enter_hours_form"):
            employee_id = st.selectbox(
                "Employee", active_employees["id"],
                format_func=lambda eid: active_employees.loc[active_employees.id == eid, "name"].iloc[0],
            )
            col1, col2, col3 = st.columns(3)
            with col1:
                year = st.number_input("Year", min_value=2000, max_value=2100, value=date.today().year, step=1)
            with col2:
                month = st.selectbox("Month", range(1, 13), format_func=lambda m: MONTH_NAMES[m - 1],
                                      index=date.today().month - 1)
            with col3:
                hours = st.number_input("Hours", min_value=0.0, step=0.5)

            if st.form_submit_button("Save"):
                db.upsert_hours(employee_id, int(year), int(month), float(hours))
                st.success(f"Saved {hours} hours for {MONTH_NAMES[month - 1]} {year}.")

# ---------------------------------------------------------------- All Records
elif page == "All Records":
    st.header("All Records")

    all_hours = db.get_all_hours()
    if all_hours.empty:
        st.info("No hours recorded yet.")
    else:
        all_hours["period"] = all_hours.apply(
            lambda r: f"{MONTH_NAMES[int(r.month) - 1][:3]} {int(r.year)}", axis=1
        )
        pivot = all_hours.pivot_table(index="employee", columns="period", values="hours", aggfunc="sum")
        st.dataframe(pivot, use_container_width=True)

# ---------------------------------------------------------------- Export: Month
elif page == "Export — Month (All Employees)":
    st.header("Export — All Employees for a Month")

    col1, col2 = st.columns(2)
    with col1:
        year = st.number_input("Year", min_value=2000, max_value=2100, value=date.today().year, step=1)
    with col2:
        month = st.selectbox("Month", range(1, 13), format_func=lambda m: MONTH_NAMES[m - 1],
                              index=date.today().month - 1)

    month_df = db.get_hours_for_month(int(year), int(month))
    if month_df.empty:
        st.info("No hours recorded for that month.")
    else:
        st.dataframe(month_df.rename(columns={"employee": "Employee", "hours": "Hours"}),
                     use_container_width=True, hide_index=True)
        excel_bytes, pdf_bytes = exports.month_export(int(year), int(month), month_df)
        label = f"{exports.GERMAN_MONTH_NAMES[int(month) - 1]}_{int(year)}"
        col1, col2 = st.columns(2)
        with col1:
            st.download_button("Download Excel", excel_bytes, file_name=f"Stunden_{label}.xlsx",
                                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
        with col2:
            st.download_button("Download PDF", pdf_bytes, file_name=f"Stunden_{label}.pdf", mime="application/pdf")

# ---------------------------------------------------------------- Export: Employee
elif page == "Export — Employee History":
    st.header("Export — One Employee's History")

    employees = db.list_employees()
    if employees.empty:
        st.info("No employees yet.")
    else:
        employee_id = st.selectbox(
            "Employee", employees["id"],
            format_func=lambda eid: employees.loc[employees.id == eid, "name"].iloc[0],
        )
        employee_name = employees.loc[employees.id == employee_id, "name"].iloc[0]
        available = db.get_available_periods_for_employee(employee_id)

        if not available:
            st.info("This employee has no recorded hours yet.")
        else:
            period_labels = {p: f"{MONTH_NAMES[p[1] - 1]} {p[0]}" for p in available}
            selected = st.multiselect(
                "Months to include (leave empty for all)",
                options=available,
                format_func=lambda p: period_labels[p],
            )
            periods = selected if selected else None
            emp_df = db.get_hours_for_employee(employee_id, periods)

            display = emp_df.copy()
            display["Month"] = display["month"].apply(lambda m: MONTH_NAMES[m - 1])
            st.dataframe(display.rename(columns={"year": "Year", "hours": "Hours"})[["Year", "Month", "Hours"]],
                         use_container_width=True, hide_index=True)

            excel_bytes, pdf_bytes = exports.employee_export(employee_name, emp_df)
            safe_name = employee_name.strip().replace(" ", "_")
            col1, col2 = st.columns(2)
            with col1:
                st.download_button("Download Excel", excel_bytes, file_name=f"Stunden_{safe_name}.xlsx",
                                    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
            with col2:
                st.download_button("Download PDF", pdf_bytes, file_name=f"Stunden_{safe_name}.pdf", mime="application/pdf")
