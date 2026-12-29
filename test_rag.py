import csv
import re
import tempfile
import unittest
from pathlib import Path

from answer import check_reply
from chunking import by_rule, fixed
from evaluate import keep_marks, load_questions, problems, rank_of_evidence, score_answer
from read_rules import PDF, group_blocks, read_all, read_fee_policy


class GroupTests(unittest.TestCase):
    def test_number_printed_on_the_second_page(self):
        pages = [(1, [("6. Attendance", ""), ("", "first half")]),
                 (2, [("R 6.1", "second half"), ("R 6.2", "next rule")])]
        rules = group_blocks(pages)
        self.assertEqual([r["rule"] for r in rules], ["R 6.1", "R 6.2"])
        self.assertEqual(rules[0]["text"], "first half second half")

    def test_text_continues_on_the_next_page(self):
        rules = group_blocks([(1, [("R 6.1", "start")]), (2, [("", "end"), ("R 6.2", "x")])])
        self.assertEqual(rules[0]["text"], "start end")


class ChunkTests(unittest.TestCase):
    rules = [{"rule": f"R 1.{i}", "section": "1. Test", "text": f"line {i}\n" * 90} for i in range(1, 6)]

    def test_fixed_windows_cover_everything_and_overlap(self):
        chunks = fixed(self.rules, size=100, overlap=20)
        self.assertEqual({r for c in chunks for r in c["rules"]}, {r["rule"] for r in self.rules})
        self.assertTrue(all(len(c["text"]) <= 100 for c in chunks))

    def test_by_rule_never_mixes_rules_or_loses_lines(self):
        chunks = by_rule(self.rules, limit=200)
        self.assertTrue(all(len(c["rules"]) == 1 for c in chunks))
        self.assertEqual(sum(c["text"].count("line") for c in chunks), 450)


class AnswerTests(unittest.TestCase):
    passages = [{"rules": ["R 6.1"], "text": "A minimum of 75%\nattendance"}]

    def test_made_up_citation_is_not_accepted(self):
        reply = {"found": True, "answer": "75%", "citations": ["R 99.9"]}
        self.assertFalse(check_reply(reply, self.passages)["found"])

    def test_real_citation_is_kept(self):
        reply = {"found": True, "answer": "75%", "citations": ["R 6.1", "R 99.9", "R 6.1"]}
        self.assertEqual(check_reply(reply, self.passages)["citations"], ["R 6.1"])

    def test_citation_to_a_clause_counts_as_its_rule(self):
        for cited in ("R 6.1(ii)", "R 6.1 ii", "R 6.1 (6. Attendance)", "R6.1"):
            reply = {"found": True, "answer": "75%", "citations": [cited]}
            self.assertEqual(check_reply(reply, self.passages)["citations"], ["R 6.1"])
        reply = {"found": True, "answer": "75%", "citations": ["R 6.10"]}
        self.assertFalse(check_reply(reply, self.passages)["found"])

    def test_marks_survive_a_second_run(self):
        row = {"strategy": "fixed", "id": "s1", "got": "a\nb", "your_mark": ""}
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder, "answers.csv")
            with open(path, "w", newline="", encoding="utf-8-sig") as file:
                writer = csv.DictWriter(file, row)
                writer.writeheader()
                writer.writerow({**row, "your_mark": "correct"})
            rows = [dict(row), {**row, "got": "changed"}]
            keep_marks(rows, path)
        self.assertEqual([r["your_mark"] for r in rows], ["correct", ""])

    def test_scoring(self):
        question = {"answer": "75%", "rules": ["R 6.1"], "key_facts": ["75"],
                    "evidence": ["minimum of 75% attendance"]}
        self.assertEqual(rank_of_evidence(question, self.passages), 1)
        self.assertIsNone(rank_of_evidence(question, [{"text": "other"}]))
        good = {"found": True, "answer": "You need 75%.", "citations": ["R 6.1"]}
        self.assertEqual(score_answer(question, good), {"auto_check": True, "cited_right_rule": True})
        unknown = {"answer": None}
        self.assertFalse(score_answer(unknown, good)["auto_check"])  # guessing is a failure


@unittest.skipUnless(PDF.exists(), "run get_rulebook.py first")
class RulebookTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rules = read_all()

    def test_every_rule_is_numbered_once_and_in_order(self):
        names = [r["rule"] for r in self.rules]
        self.assertEqual(len(names), len(set(names)))
        previous = (0, 0)
        for name in names:
            if match := re.fullmatch(r"R (\d+)\.(\d+)", name):
                current = tuple(map(int, match.groups()))
                self.assertIn(current, [(previous[0], previous[1] + 1), (previous[0] + 1, 1)])
                previous = current
        self.assertEqual(len(read_fee_policy()), 7)

    def test_questions_match_the_rules(self):
        self.assertEqual(problems(load_questions(), self.rules), [])


if __name__ == "__main__":
    unittest.main()
