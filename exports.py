from io import BytesIO

import pandas as pd
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer

GERMAN_MONTH_NAMES = [
    "Januar", "Februar", "März", "April", "Mai", "Juni",
    "Juli", "August", "September", "Oktober", "November", "Dezember",
]

TABLE_STYLE = TableStyle([
    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#2c3e50")),
    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
    ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f4f6f7")]),
    ("ALIGN", (1, 0), (-1, -1), "CENTER"),
    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
    ("TOPPADDING", (0, 0), (-1, -1), 6),
    ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
])


def _build_pdf(title: str, headers: list, rows: list) -> bytes:
    buffer = BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=letter)
    styles = getSampleStyleSheet()
    elements = [Paragraph(title, styles["Title"]), Spacer(1, 12)]
    table = Table([headers] + rows, hAlign="LEFT")
    table.setStyle(TABLE_STYLE)
    elements.append(table)
    doc.build(elements)
    return buffer.getvalue()


def _build_excel(df: pd.DataFrame) -> bytes:
    buffer = BytesIO()
    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        df.to_excel(writer, index=False, sheet_name="Stunden")
    return buffer.getvalue()


def month_export(year: int, month: int, df: pd.DataFrame):
    """df has columns: employee, hours"""
    title = f"Arbeitsstunden — {GERMAN_MONTH_NAMES[month - 1]} {year}"
    display_df = df.rename(columns={"employee": "Mitarbeiter", "hours": "Stunden"})
    excel_bytes = _build_excel(display_df)
    rows = [[r.employee, f"{r.hours:g}"] for r in df.itertuples()]
    pdf_bytes = _build_pdf(title, ["Mitarbeiter", "Stunden"], rows)
    return excel_bytes, pdf_bytes


def employee_export(employee_name: str, df: pd.DataFrame):
    """df has columns: year, month, hours"""
    title = f"Arbeitsstunden — {employee_name}"
    display_df = df.copy()
    display_df["Monat"] = display_df["month"].apply(lambda m: GERMAN_MONTH_NAMES[m - 1])
    display_df = display_df.rename(columns={"year": "Jahr", "hours": "Stunden"})[
        ["Jahr", "Monat", "Stunden"]
    ]
    excel_bytes = _build_excel(display_df)
    rows = [[r.Jahr, r.Monat, f"{r.Stunden:g}"] for r in display_df.itertuples()]
    pdf_bytes = _build_pdf(title, ["Jahr", "Monat", "Stunden"], rows)
    return excel_bytes, pdf_bytes


def full_backup_export(employees_df: pd.DataFrame, hours_df: pd.DataFrame) -> bytes:
    """A raw, complete dump of every employee and every hours record, for backup
    purposes rather than presentation — kept in plain English regardless of the
    other exports' German localization."""
    buffer = BytesIO()
    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        employees_df.rename(columns={"name": "Name", "is_active": "Active"}).to_excel(
            writer, index=False, sheet_name="Employees"
        )
        hours_df.rename(columns={"employee": "Employee", "year": "Year", "month": "Month", "hours": "Hours"}).to_excel(
            writer, index=False, sheet_name="Hours"
        )
    return buffer.getvalue()
