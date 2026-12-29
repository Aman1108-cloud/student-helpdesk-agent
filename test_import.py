import tempfile
import unittest
from contextlib import closing
from datetime import datetime
from pathlib import Path

import pandas as pd

import clean
from database import connect, connect_read_only
from import_data import SHEETS, import_file
from make_sample_data import build


class CleanTests(unittest.TestCase):
    def test_roll_numbers(self):
        for messy in ("24CSE002", " 24cse002 ", "24CSE-002"):
            self.assertEqual(clean.roll_no(messy), "24CSE002")

    def test_amounts(self):
        for messy in (45000, "45,000", "₹45,000", "Rs. 45000"):
            self.assertEqual(clean.rupees(messy), 45000)
        for bad in ("-500", "pending", None, "0"):
            with self.assertRaises(ValueError):
                clean.rupees(bad)

    def test_dates_are_day_first(self):
        for messy in ("2026-07-05", "05/07/2026", "05 Jul 2026", datetime(2026, 7, 5)):
            self.assertEqual(clean.iso_date(messy), "2026-07-05")
        with self.assertRaises(ValueError):
            clean.iso_date("31/02/2026")


class ImportTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.excel, self.db = Path(folder.name, "in.xlsx"), Path(folder.name, "test.db")
        self.write(build())

    def write(self, sheets):
        with pd.ExcelWriter(self.excel) as writer:
            for sheet, rows in sheets.items():
                pd.DataFrame(rows, dtype=object).to_excel(writer, sheet_name=sheet, index=False)

    def dump(self):
        with closing(connect_read_only(self.db)) as con:
            tables = [s[1] for s in SHEETS] + ["rejected_rows"]
            return {t: [tuple(r) for r in con.execute(f"SELECT * FROM {t}")] for t in tables}

    def test_counts_and_rejections(self):
        results = import_file(self.excel, self.db)
        self.assertEqual(results["Students"], (60, 1, 4))
        self.assertEqual(results["Attendance"], (240, 0, 3))
        self.assertEqual(results["Fees"], (120, 0, 0))
        self.assertEqual(results["Payments"][1:], (1, 3))

    def test_second_import_changes_nothing(self):
        import_file(self.excel, self.db)
        first = self.dump()
        import_file(self.excel, self.db)
        self.assertEqual(self.dump(), first)

    def test_corrected_value_is_updated(self):
        import_file(self.excel, self.db)
        sheets = build()
        sheets["Students"][0]["Name"] = "New Name"
        self.write(sheets)
        import_file(self.excel, self.db)
        self.assertIn("New Name", [row[1] for row in self.dump()["students"]])

    def test_failed_import_keeps_old_data(self):
        import_file(self.excel, self.db)
        before = self.dump()
        sheets = build()
        sheets["Payments"] = [{"Wrong Column": 1}]
        self.write(sheets)
        with self.assertRaises(KeyError):
            import_file(self.excel, self.db)
        self.assertEqual(self.dump(), before)

    def test_read_only_connection_refuses_writes(self):
        connect(self.db).close()
        with closing(connect_read_only(self.db)) as con:
            with self.assertRaises(Exception):
                con.execute("DELETE FROM students")


if __name__ == "__main__":
    unittest.main()
