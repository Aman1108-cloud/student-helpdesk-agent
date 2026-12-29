import unittest

import policy
from read_rules import PDF, read_all, read_fee_policy


class FineTests(unittest.TestCase):
    def test_days_and_fine(self):
        for today, expected in (("2026-10-01", (0, 0)), ("2026-10-15", (0, 0)), ("2026-10-25", (10, 0)),
                                ("2026-10-26", (11, 50)), ("2026-10-30", (15, 250)), ("2026-12-04", (50, 2000)),
                                ("2026-12-30", (76, 2000))):
            self.assertEqual(policy.late_fine("2026-10-15", today), expected)


class ExamTests(unittest.TestCase):
    def test_attendance_limits(self):
        for lowest, text in ((75.0, "meets"), (74.9, "ask the Principal"), (60.0, "ask the Principal"),
                             (59.9, "cannot condone")):
            self.assertIn(text, policy.attendance_status(lowest))

    def test_both_problems_are_reported(self):
        status = policy.exam_status(60.5, 45000)
        for text in ("cannot sit", "R 6.2", "F 4", "45,000"):
            self.assertIn(text, status)
        self.assertIn("nothing in the record stops", policy.exam_status(75.0, 0))
        self.assertIn("cannot sit", policy.exam_status(100.0, 1))


class MatchesDocumentsTests(unittest.TestCase):
    def test_fee_numbers(self):
        rules = {r["rule"]: r["text"] for r in read_fee_policy()}
        for text in (f"within {policy.FINE_FREE_DAYS} days", f"Rs. {policy.FINE_PER_DAY} per day",
                     f"Rs. {policy.MAX_FINE:,}"):
            self.assertIn(text, rules["F 2"])
        self.assertIn("cannot download the hall ticket", rules["F 4"])

    @unittest.skipUnless(PDF.exists(), "run get_rulebook.py first")
    def test_attendance_numbers(self):
        rules = {r["rule"]: r["text"] for r in read_all()}
        self.assertIn(f"minimum attendance of {policy.MIN_ATTENDANCE}% is required for each course", rules["R 7.10"])
        self.assertIn(f"less than {policy.MIN_ATTENDANCE}% but greater than or equal to {policy.MIN_CONDONABLE}%",
                      rules["R 6.2"])
        for text in ("any two semesters", "pay a fee"):
            self.assertIn(text, rules["R 6.2"])


if __name__ == "__main__":
    unittest.main()
