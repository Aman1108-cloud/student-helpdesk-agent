"""Create data/college_records.xlsx: made-up records with realistic mistakes.

Every name, roll number and payment here is invented.
"""
import random
from datetime import date, timedelta
from pathlib import Path

import pandas as pd

OUT = Path(__file__).parent / "data" / "college_records.xlsx"

FIRST = ["Aarav", "Diya", "Kabir", "Meera", "Rohan", "Isha", "Vivaan", "Anaya",
         "Arjun", "Sara", "Dev", "Nisha", "Farhan", "Tara", "Joseph"]
LAST = ["Sharma", "Reddy", "Khan", "Das", "Patel", "Nair", "Singh", "Thomas"]
COURSES = {
    3: ["Data Structures", "Discrete Mathematics", "Digital Logic", "Python Programming"],
    5: ["Database Systems", "Operating Systems", "Computer Networks", "Machine Learning"],
    7: ["Cloud Computing", "Information Security", "Compiler Design", "Deep Learning"],
}
DUE = {1: date(2026, 7, 15), 2: date(2026, 10, 15)}
FEE = 45000


def messy_date(day, rng):
    return rng.choice([day.isoformat(), day.strftime("%d/%m/%Y"),
                       day.strftime("%d %b %Y"), day])


def messy_amount(amount, rng):
    return rng.choice([amount, f"{amount:,}", f"₹{amount:,}", f"Rs. {amount}"])


def messy_roll(roll, rng):
    return rng.choice([roll, roll, roll, roll.lower(), f" {roll} ", f"{roll[:5]}-{roll[5:]}"])


def build(seed=7):
    rng = random.Random(seed)
    names = rng.sample([f"{f} {l}" for f in FIRST for l in LAST], 60)
    courses = [{"Course Code": f"CS{sem}0{i}", "Title": title, "Semester": sem}
               for sem, titles in COURSES.items() for i, title in enumerate(titles, 1)]
    students, attendance, fees, payments = [], [], [], []
    receipt = 1001

    for n, name in enumerate(names):
        sem = [3, 5, 7][n % 3]
        roll = f"{ {3: 25, 5: 24, 7: 23}[sem] }CSE{n + 1:03d}"
        students.append({
            "Roll No": messy_roll(roll, rng),
            "Name": rng.choice([name, name, name.upper(), f"  {name.lower()} "]),
            "Programme": rng.choice(["B.Tech CSE", "B.Tech CSE", "btech cse", "B.TECH CSE "]),
            "Semester": sem,
            "Email": f"{roll.lower()}@example.com",
        })
        # Most students attend well; some do not.
        rate = rng.choices([0.92, 0.80, 0.62], [5, 3, 2])[0]
        for course in (c for c in courses if c["Semester"] == sem):
            held = rng.randint(36, 44)
            attended = min(held, max(0, round(held * rng.gauss(rate, 0.05))))
            attendance.append({"Roll No": messy_roll(roll, rng),
                               "Course Code": course["Course Code"],
                               "Classes Held": held, "Classes Attended": attended})
        for part, due in DUE.items():
            fees.append({"Roll No": roll, "Instalment": part,
                         "Amount Due": messy_amount(FEE, rng), "Due Date": messy_date(due, rng)})
            how = rng.choices(["full", "split", "part", "none"],
                              [90, 5, 3, 2] if part == 1 else [60, 12, 13, 15])[0]
            amounts = {"full": [FEE], "split": [25000, 20000], "part": [20000], "none": []}[how]
            for amount in amounts:
                paid = due + timedelta(days=rng.randint(-10, 12))
                payments.append({"Receipt No": f"R{receipt}", "Roll No": messy_roll(roll, rng),
                                 "Instalment": part, "Amount": messy_amount(amount, rng),
                                 "Paid On": messy_date(paid, rng)})
                receipt += 1

    # Mistakes the import must catch.
    students += [
        dict(students[4]),                                            # exact repeat
        {**students[9], "Semester": 1},                               # same roll, other facts
        {"Roll No": None, "Name": "No Roll", "Programme": "B.Tech CSE",
         "Semester": 3, "Email": "none@example.com"},
        {"Roll No": "25CSE901", "Name": "Bad Semester", "Programme": "B.Tech CSE",
         "Semester": 11, "Email": "25cse901@example.com"},
        {"Roll No": "25CSE902", "Name": "Bad Email", "Programme": "B.Tech CSE",
         "Semester": 3, "Email": "not-an-email"},
    ]
    attendance += [
        {"Roll No": "24CSE002", "Course Code": "CS999", "Classes Held": 40, "Classes Attended": 30},
        {"Roll No": "25CSE999", "Course Code": "CS301", "Classes Held": 40, "Classes Attended": 30},
        {"Roll No": "25CSE001", "Course Code": "CS701", "Classes Held": 40, "Classes Attended": 48},
    ]
    payments += [
        dict(payments[0]),                                            # exact repeat
        {"Receipt No": "R9001", "Roll No": "25CSE001", "Instalment": 1,
         "Amount": "-500", "Paid On": "2026-07-10"},
        {"Receipt No": "R9002", "Roll No": "24CSE002", "Instalment": 1,
         "Amount": "pending", "Paid On": "2026-07-10"},
        {"Receipt No": "R9003", "Roll No": "23CSE003", "Instalment": 2,
         "Amount": 45000, "Paid On": "31/02/2026"},
    ]
    return {"Students": students, "Courses": courses, "Attendance": attendance,
            "Fees": fees, "Payments": payments}


if __name__ == "__main__":
    OUT.parent.mkdir(exist_ok=True)
    with pd.ExcelWriter(OUT, engine="openpyxl") as writer:
        for sheet, rows in build().items():
            pd.DataFrame(rows, dtype=object).to_excel(writer, sheet_name=sheet, index=False)
    print(f"Created {OUT.name}")
