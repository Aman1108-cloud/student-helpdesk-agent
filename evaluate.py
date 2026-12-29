"""Measure the document search and the answers.

    .venv\\Scripts\\python evaluate.py            search only (fast)
    .venv\\Scripts\\python evaluate.py --answers  also ask the chat model (minutes)

Search: does a retrieved passage contain the sentence that answers the question?
Answers: automatic checks only. They look for key facts and citations, so they
cannot prove an answer is right. Read results/answers.csv and fill in the
your_mark column (correct / partly / wrong) for the real answer-quality score.
"""
import argparse
import csv
import json
import re
from pathlib import Path

from chunking import STRATEGIES
from read_rules import read_all
from search import search

HERE = Path(__file__).parent
QUESTIONS = HERE / "eval" / "questions.json"
RESULTS = HERE / "results"
TOP = 5


def flat(text):
    return " ".join(text.split()).lower()


def load_questions():
    return json.loads(QUESTIONS.read_text(encoding="utf-8"))


def problems(questions, rules):
    """Mistakes in the test set itself, which would make every score wrong."""
    text = {r["rule"]: flat(r["text"]) for r in rules}
    found = []
    if len({q["id"] for q in questions}) != len(questions):
        found.append("two questions share an id")
    for q in questions:
        if q["answer"] is None:
            continue  # deliberately not covered by the rules
        if not q["evidence"] or not q["rules"] or not q["key_facts"]:
            found.append(f"{q['id']}: needs rules, evidence and key_facts")
        for rule in q["rules"]:
            if rule not in text:
                found.append(f"{q['id']}: there is no rule {rule}")
        for sentence in q["evidence"]:
            if not any(flat(sentence) in text.get(rule, "") for rule in q["rules"]):
                found.append(f"{q['id']}: evidence not found in its rules: {sentence}")
    return found


def rank_of_evidence(question, passages):
    """Position (1 = best) of the first passage holding the evidence, or None."""
    for rank, passage in enumerate(passages, 1):
        if any(flat(e) in flat(passage["text"]) for e in question["evidence"]):
            return rank
    return None


def score_answer(question, result):
    if question["answer"] is None:
        return {"auto_check": not result["found"], "cited_right_rule": ""}
    return {"auto_check": result["found"] and all(
                re.search(fact, result["answer"], re.IGNORECASE) for fact in question["key_facts"]),
            "cited_right_rule": bool(set(result["citations"]) & set(question["rules"]))}


def keep_marks(rows, path):
    """Copy your marks from the last run onto answers that have not changed."""
    if not path.exists():
        return
    with open(path, newline="", encoding="utf-8-sig") as file:
        old = {(r["strategy"], r["id"], r["got"]): r["your_mark"] for r in csv.DictReader(file)}
    for row in rows:
        row["your_mark"] = old.get((row["strategy"], row["id"], row["got"]), "")


def share(values):
    values = list(values)
    return f"{sum(map(bool, values))}/{len(values)}"


def main(with_answers):
    questions = load_questions()
    mistakes = problems(questions, read_all())
    if mistakes:
        raise SystemExit("Fix eval/questions.json first:\n  " + "\n  ".join(mistakes))
    covered = [q for q in questions if q["answer"] is not None]
    lines = [f"{len(questions)} questions, {len(questions) - len(covered)} of them not covered by the rules.", "",
             "| Search | Found in top 1 | Found in top 5 | Mean reciprocal rank | Characters read |",
             "|---|---|---|---|---|"]
    misses, retrieved = [], {}
    for strategy in STRATEGIES:
        ranks, size = [], 0
        for q in questions:
            retrieved[strategy, q["id"]] = search(q["question"], strategy, TOP)
        for q in covered:
            passages = retrieved[strategy, q["id"]]
            ranks.append(rank_of_evidence(q, passages))
            size += sum(len(p["text"]) for p in passages)
            if ranks[-1] is None:
                misses.append(f"- {strategy}, {q['id']}: {q['question']}")
        lines.append(f"| {strategy} | {share(r == 1 for r in ranks)} | {share(ranks)} "
                     f"| {sum(1 / r for r in ranks if r) / len(ranks):.2f} | {size // len(covered)} |")
    lines += ["", "Evidence not found in the top 5:", *(misses or ["- none"])]

    RESULTS.mkdir(exist_ok=True)
    if with_answers:
        from answer import answer
        rows = []
        for strategy in STRATEGIES:
            for q in questions:
                result = answer(q["question"], retrieved[strategy, q["id"]])
                rows.append({"strategy": strategy, "id": q["id"], "question": q["question"],
                             "expected": q["answer"] or "(should say it does not know)",
                             "got": result["answer"], "citations": ", ".join(result["citations"]),
                             **score_answer(q, result), "your_mark": "",
                             "raw_reply": json.dumps(result["raw"], ensure_ascii=False)})
                print(f"{strategy} {q['id']}: {'ok' if rows[-1]['auto_check'] else 'CHECK'}", flush=True)
        keep_marks(rows, RESULTS / "answers.csv")
        with open(RESULTS / "answers.csv", "w", newline="", encoding="utf-8-sig") as file:
            writer = csv.DictWriter(file, rows[0])
            writer.writeheader()
            writer.writerows(rows)
        lines += ["", "| Answers | Passed automatic check | Cited a right rule |", "|---|---|---|"]
        for strategy in STRATEGIES:
            mine = [r for r in rows if r["strategy"] == strategy]
            lines.append(f"| {strategy} | {share(r['auto_check'] for r in mine)} | "
                         f"{share(r['cited_right_rule'] for r in mine if r['cited_right_rule'] != '')} |")
    report = "\n".join(lines)
    (RESULTS / ("with_answers.md" if with_answers else "search.md")).write_text(report + "\n", encoding="utf-8")
    print("\n" + report)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    parser.add_argument("--answers", action="store_true")
    main(parser.parse_args().answers)
