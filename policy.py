"""The few rules that need arithmetic or a yes/no decision, worked out in Python.

A language model is unreliable at counting days and comparing limits, so it is
given the result and only has to explain it. test_policy.py checks that these
numbers still match the rule documents.
"""
from datetime import date

MIN_ATTENDANCE = 75      # R 7.10, percent in each course
MIN_CONDONABLE = 60      # R 6.2, percent
FINE_FREE_DAYS = 10      # F 2
FINE_PER_DAY = 50        # F 2, rupees
MAX_FINE = 2000          # F 2, rupees for each instalment


def late_fine(due_date, today):
    """Return (days late, fine in rupees) for an instalment paid today."""
    days = max(0, (date.fromisoformat(today) - date.fromisoformat(due_date)).days)
    return days, min(MAX_FINE, max(0, days - FINE_FREE_DAYS) * FINE_PER_DAY)


def attendance_status(lowest):
    if lowest >= MIN_ATTENDANCE:
        return f"Lowest course attendance {lowest}%: meets the {MIN_ATTENDANCE}% needed in each course (R 7.10)."
    if lowest >= MIN_CONDONABLE:
        return (f"Lowest course attendance {lowest}%: below the {MIN_ATTENDANCE}% needed in each course (R 7.10). "
                f"It is between {MIN_CONDONABLE}% and {MIN_ATTENDANCE}%, so the student can ask the Principal to "
                "condone it for medical reasons or a personal emergency. That needs the Principal's approval and a "
                "fee for each course, and is possible in only two semesters (R 6.2).")
    return (f"Lowest course attendance {lowest}%: below the {MIN_ATTENDANCE}% needed in each course (R 7.10), and "
            f"below {MIN_CONDONABLE}%, so the Principal cannot condone it either (R 6.2).")


def fee_status(overdue):
    if not overdue:
        return "Fees: nothing overdue, so fees do not block the hall ticket (F 4)."
    return (f"Fees: Rs. {overdue:,} overdue. This blocks the hall ticket until it is paid or an extension is "
            "approved (F 4).")


def exam_status(lowest, overdue):
    clear = lowest >= MIN_ATTENDANCE and not overdue
    return "\n".join([
        "Result: " + ("nothing in the record stops this student sitting the exam." if clear else
                      "as things stand, the student cannot sit the exam. Explain every problem below."),
        attendance_status(lowest), fee_status(overdue),
        "Not in the record: disciplinary action, and the lower limits for students with disabilities (70%) or "
        "eligible for menstrual leave (73%) (R 7.10)."])
