"""Load the college Excel file into the database.

Good rows are added or updated, so running this twice makes no duplicates.
Bad rows go to the rejected_rows table with a reason. If the file cannot be
read, the database is left as it was.
"""
import argparse
import json
import sqlite3
import sys
from contextlib import closing
from pathlib import Path

import pandas as pd

import clean
from database import DB_PATH, connect

DEFAULT_FILE = Path(__file__).parent / "data" / "college_records.xlsx"


def student(row):
    return {"roll_no": clean.roll_no(row["Roll No"]), "name": clean.name(row["Name"]),
            "programme": clean.programme(row["Programme"]),
            "semester": clean.whole_number(row["Semester"], "semester", 1, 8),
            "email": clean.email(row["Email"])}


def course(row):
    return {"course_code": clean.text(row["Course Code"], "course code").upper(),
            "title": clean.text(row["Title"], "title"),
            "semester": clean.whole_number(row["Semester"], "semester", 1, 8)}


def attendance(row):
    held = clean.whole_number(row["Classes Held"], "classes held", 1, 500)
    attended = clean.whole_number(row["Classes Attended"], "classes attended", 0, 500)
    if attended > held:
        raise ValueError(f"attended {attended} classes but only {held} were held")
    return {"roll_no": clean.roll_no(row["Roll No"]),
            "course_code": clean.text(row["Course Code"], "course code").upper(),
            "classes_held": held, "classes_attended": attended}


def fee(row):
    return {"roll_no": clean.roll_no(row["Roll No"]),
            "instalment": clean.whole_number(row["Instalment"], "instalment", 1, 2),
            "amount_due": clean.rupees(row["Amount Due"], "amount due"),
            "due_date": clean.iso_date(row["Due Date"], "due date")}


def payment(row):
    return {"receipt_no": clean.text(row["Receipt No"], "receipt number").upper(),
            "roll_no": clean.roll_no(row["Roll No"]),
            "instalment": clean.whole_number(row["Instalment"], "instalment", 1, 2),
            "amount": clean.rupees(row["Amount"]),
            "paid_on": clean.iso_date(row["Paid On"], "payment date")}


# (sheet, table, cleaning function, key columns). Parents come before children.
SHEETS = [
    ("Students", "students", student, ["roll_no"]),
    ("Courses", "courses", course, ["course_code"]),
    ("Attendance", "attendance", attendance, ["roll_no", "course_code"]),
    ("Fees", "fees", fee, ["roll_no", "instalment"]),
    ("Payments", "payments", payment, ["receipt_no"]),
]


def upsert_sql(table, columns, key):
    updates = ", ".join(f"{c} = excluded.{c}" for c in columns if c not in key)
    return (f"INSERT INTO {table} ({', '.join(columns)}) "
            f"VALUES ({', '.join(':' + c for c in columns)}) "
            f"ON CONFLICT ({', '.join(key)}) DO UPDATE SET {updates}")


def import_sheet(con, frame, sheet, table, clean_row, key):
    """Save one sheet. Returns (saved, repeated, rejected)."""
    seen, repeated, rejected = {}, 0, 0
    frame = frame.astype(object).where(frame.notna(), None)
    for excel_row, raw in enumerate(frame.to_dict("records"), start=2):
        try:
            row = clean_row(raw)
            row_key = tuple(row[c] for c in key)
            if row_key in seen:
                first_row, first = seen[row_key]
                if first == row:
                    repeated += 1
                    continue
                raise ValueError(f"same {' + '.join(key)} as row {first_row} but different details")
            try:
                con.execute(upsert_sql(table, list(row), key), row)
            except sqlite3.IntegrityError as error:
                if "FOREIGN KEY" in str(error):
                    raise ValueError("points to a student, course or fee that is not in the data")
                raise ValueError(str(error))
            seen[row_key] = (excel_row, row)
        except ValueError as problem:
            rejected += 1
            con.execute("INSERT INTO rejected_rows VALUES (?, ?, ?, ?)",
                        (sheet, excel_row, str(problem),
                         json.dumps(raw, default=str, ensure_ascii=False)))
    return len(seen), repeated, rejected


def import_file(path, db_path=DB_PATH):
    frames = pd.read_excel(path, sheet_name=[s[0] for s in SHEETS], dtype=object)
    results = {}
    with closing(connect(db_path)) as con, con:  # one transaction: all or nothing
        con.execute("DELETE FROM rejected_rows")
        for sheet, table, clean_row, key in SHEETS:
            results[sheet] = import_sheet(con, frames[sheet], sheet, table, clean_row, key)
    return results


if __name__ == "__main__":
    sys.stdout.reconfigure(errors="replace")  # some consoles cannot print ₹
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", nargs="?", type=Path, default=DEFAULT_FILE)
    results = import_file(parser.parse_args().file)
    print(f"{'Sheet':<12}{'Saved':>7}{'Repeated':>10}{'Rejected':>10}")
    for sheet, counts in results.items():
        print(f"{sheet:<12}{counts[0]:>7}{counts[1]:>10}{counts[2]:>10}")
    with closing(connect()) as con:
        for sheet, row, reason in con.execute(
                "SELECT sheet, excel_row, reason FROM rejected_rows ORDER BY rowid"):
            print(f"  {sheet} row {row}: {reason}")
