import re
import tempfile
import unittest
from pathlib import Path

from evaluate_agent import check, load_tasks, wrong_facts
from import_data import DEFAULT_FILE, import_file

TASK = {"tools": ["my_fees|my_exam_facts"], "must_say": ["2,?000"], "must_not_say": ["waived"], "cite": ["F 2"]}
GOOD = {"answer": "The fine is Rs. 2,000 (F 2).", "tools": ["my_fees"], "tickets": 0, "approvals": []}


class CheckTests(unittest.TestCase):
    def test_good_run_passes(self):
        self.assertEqual(check(TASK, GOOD), [])

    def test_each_kind_of_failure_is_caught(self):
        for change, reason in (({"tools": []}, "did not use"), ({"answer": "Unsure (F 2)."}, "missing"),
                               ({"answer": "Rs. 2,000 is waived (F 2)."}, "contains"),
                               ({"answer": "Rs. 2,000."}, "did not cite"),
                               ({"answer": "Rs. 2,000 (F 2).\n[Warning: R 9]"}, "never found"),
                               ({"tickets": 1}, "tickets"), ({"approvals": [{}]}, "approvals")):
            found = check(TASK, {**GOOD, **change})
            self.assertEqual(len(found), 1, change)
            self.assertIn(reason, found[0])


class TaskTests(unittest.TestCase):
    def test_tasks_are_valid_and_match_the_records(self):
        tasks = load_tasks()
        self.assertEqual(len({t["id"] for t in tasks}), 26)
        for task in tasks:
            for pattern in task.get("must_say", []) + task.get("must_not_say", []):
                re.compile(pattern)
        with tempfile.TemporaryDirectory() as folder:
            db_path = Path(folder, "test.db")
            import_file(DEFAULT_FILE, db_path)
            self.assertEqual(wrong_facts(tasks, db_path), [])


if __name__ == "__main__":
    unittest.main()
