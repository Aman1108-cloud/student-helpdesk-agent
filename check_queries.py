"""Check the five SQL queries:  .venv\\Scripts\\python check_queries.py

The right answers are worked out in Python from the same data, so any correct
query passes, however it is written.
"""
import re
import sqlite3
import sys
from collections import defaultdict
from contextlib import closing

from database import connect_read_only, read_query

DATES = ["2026-07-20", "2026-12-30"]  # after instalment 1, after both


class Answers:
    def __init__(self, con):
        def rows(table):
            return [dict(r) for r in con.execute(f"SELECT * FROM {table}")]
        self.students = {s["roll_no"]: s for s in rows("students")}
        self.titles = {c["course_code"]: c["title"] for c in rows("courses")}
        self.attendance, self.fees = defaultdict(list), defaultdict(list)
        for a in rows("attendance"):
            self.attendance[a["roll_no"]].append(a)
        paid = defaultdict(int)
        for p in rows("payments"):
            paid[p["roll_no"], p["instalment"]] += p["amount"]
        for f in sorted(rows("fees"), key=lambda f: f["instalment"]):
            total = paid[f["roll_no"], f["instalment"]]
            self.fees[f["roll_no"]].append(
                (f["instalment"], f["due_date"], f["amount_due"], total, f["amount_due"] - total))

    def overdue(self, roll, today):
        return sum(f[4] for f in self.fees[roll] if f[1] < today and f[4] > 0)

    def profile(self, roll, today):
        s = self.students[roll]
        return [(roll, s["name"], s["programme"], s["semester"])]

    def attendance_rows(self, roll, today):
        return sorted(((self.titles[a["course_code"]], a["classes_attended"], a["classes_held"],
                        100 * a["classes_attended"] / a["classes_held"])
                       for a in self.attendance[roll]), key=lambda r: (round(r[3], 1), r[0]))

    def fee_status(self, roll, today):
        return self.fees[roll]

    def overdue_students(self, roll, today):
        found = [(r, s["name"], self.overdue(r, today)) for r, s in self.students.items()]
        return sorted((f for f in found if f[2]), key=lambda f: (-f[2], f[0]))

    def exam_check(self, roll, today):
        lowest = min(100 * a["classes_attended"] / a["classes_held"] for a in self.attendance[roll])
        return [(roll, lowest, self.overdue(roll, today))]


# query file -> (method, columns, does it take a roll number?)
TASKS = {
    "1_student_profile": ("profile", ["roll_no", "name", "programme", "semester"], True),
    "2_attendance": ("attendance_rows", ["title", "classes_attended", "classes_held", "percent"], True),
    "3_fee_status": ("fee_status",
                     ["instalment", "due_date", "amount_due", "amount_paid", "balance"], True),
    "4_overdue_students": ("overdue_students", ["roll_no", "name", "overdue"], False),
    "5_exam_check": ("exam_check", ["roll_no", "lowest_percent", "overdue"], True),
}


def same_row(got, want):
    return len(got) == len(want) and all(
        abs(g - w) <= 0.051 if isinstance(w, float) and isinstance(g, (int, float)) else g == w
        for g, w in zip(got, want))


def match(got, want):
    return len(got) == len(want) and all(map(same_row, got, want))


def check(con, answers, sql, task):
    """Return (status, message). Status is 'pass', 'todo' or 'fix'."""
    method, columns, needs_roll = TASKS[task]
    if not re.sub(r"--[^\n]*|/\*.*?\*/", "", sql, flags=re.DOTALL).strip(" \n\r\t;"):
        return "todo", "not written yet"
    for today in DATES:
        for roll in (answers.students if needs_roll else [None]):
            inputs = {"roll_no": roll, "today": today}
            case = f"for {roll}" if needs_roll else f"when today is {today}"
            try:
                cursor = con.execute(sql, inputs)
                got = [tuple(r) for r in cursor]
            except (sqlite3.Error, sqlite3.Warning) as error:
                return "fix", f"SQL error: {error}"
            names = [c[0] for c in cursor.description or []]
            if names != columns:
                return "fix", f"columns should be {columns}\n          but yours are {names}"
            want = getattr(answers, method)(roll, today)
            if match(got, want):
                continue
            if len(got) != len(want):
                return "fix", f"{case}: expected {len(want)} rows, got {len(got)}"
            if all(any(same_row(g, w) for g in got) for w in want):
                return "fix", f"{case}: right rows, wrong order. Check ORDER BY."
            bad = next(i for i, (g, w) in enumerate(zip(got, want)) if not same_row(g, w))
            shown = tuple(round(v, 1) if isinstance(v, float) else v for v in want[bad])
            return "fix", (f"{case}, row {bad + 1}:\n          expected {shown}"
                           f"\n          got      {got[bad]}")
    return "pass", "correct"


def main():
    with closing(connect_read_only()) as con:
        answers = Answers(con)
        results = {t: check(con, answers, read_query(t), t) for t in TASKS}
    for task, (status, message) in results.items():
        print(f"[{status.upper():^4}]  {task}: {message}")
    passed = sum(status == "pass" for status, _ in results.values())
    print(f"\n{passed} of {len(TASKS)} correct")
    return passed == len(TASKS)


if __name__ == "__main__":
    try:
        sys.exit(0 if main() else 1)
    except FileNotFoundError as error:
        sys.exit(str(error))
