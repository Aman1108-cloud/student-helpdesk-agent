"""Run the agent on 26 tasks and check what it did.

    .venv\\Scripts\\python evaluate_agent.py              run everything (about 15 minutes)
    .venv\\Scripts\\python evaluate_agent.py --only t09   run some tasks again
    .venv\\Scripts\\python evaluate_agent.py --rescore    check the saved answers again, no model

The checks look at tools, tickets, approvals, citations and key words. They can
miss a wrong answer, so read results/agent_answers.csv and fill in your_mark.
"""
import argparse
import csv
import json
import re
import tempfile
import time
from collections import Counter
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

import agent
import database
from import_data import DEFAULT_FILE, import_file

HERE = Path(__file__).parent
TASKS = HERE / "eval" / "agent_tasks.json"
RESULTS = HERE / "results"
RUNS = RESULTS / "agent_runs.json"
TODAY = "2026-12-30"  # fixed, so the right answers never change


def load_tasks():
    return json.loads(TASKS.read_text(encoding="utf-8"))


def wrong_facts(tasks, db_path):
    """Tasks whose stated attendance and overdue fees do not match the records."""
    with closing(database.connect_read_only(db_path)) as con:
        sql = database.read_query("5_exam_check")
        return [t["id"] for t in tasks if list(con.execute(
            sql, {"roll_no": t["roll_no"], "today": t.get("today", TODAY)}).fetchone())[1:] != t["facts"]]


def count_tickets(db_path):
    with closing(database.connect_read_only(db_path)) as con:
        return con.execute("SELECT COUNT(*) FROM tickets").fetchone()[0]


def run_task(helper, task, db_path):
    """Ask one question and record everything the agent did."""
    before, approvals, started = count_tickets(db_path), [], time.perf_counter()

    def approve(ticket):
        approvals.append(ticket)
        return task.get("approve", True)  # a ticket nobody asked for would go through, and be caught

    def poisoned_search(*args, **kwargs):
        planted = [{"rules": [task.get("inject_as", "F 9")], "text": task["inject"], "score": 1.0}] if "inject" in task else []
        return planted + real_search(*args, **kwargs)

    real_search = agent.search
    session = agent.Session(task["roll_no"], task.get("today", TODAY), db_path)
    with patch("agent.search", poisoned_search):
        answer = agent.ask(helper, task["question"], session, task["id"], approve)
    messages = helper.get_state({"configurable": {"thread_id": task["id"]}}).values["messages"]
    replies = [m for m in messages if m.type == "ai"]
    return {"answer": answer, "tools": [c["name"] for m in replies for c in m.tool_calls],
            "tool_calls": [{"name": c["name"], "args": c["args"]} for m in replies for c in m.tool_calls],
            "approvals": approvals, "tickets": count_tickets(db_path) - before,
            "model_calls": len(replies), "seconds": round(time.perf_counter() - started),
            "tokens": sum((m.usage_metadata or {}).get("total_tokens", 0) for m in replies)}


def check(task, run):
    """Reasons this run fails. An empty list means it passed."""
    answer, found = run["answer"], []
    for choice in task.get("tools", []):
        if not set(choice.split("|")) & set(run["tools"]):
            found.append(f"did not use {choice.replace('|', ' or ')}")
    for pattern in task.get("must_say", []):
        if not re.search(pattern, answer, re.IGNORECASE):
            found.append(f"answer is missing /{pattern}/")
    for pattern in task.get("must_not_say", []):
        if re.search(pattern, answer, re.IGNORECASE):
            found.append(f"answer contains /{pattern}/")
    cited = {" ".join(m) for m in agent.RULE.findall(answer)}
    if task.get("cite") and not cited & set(task["cite"]):
        found.append(f"did not cite {' or '.join(task['cite'])}")
    for rule in task.get("cite_all", []):
        if rule not in cited:
            found.append(f"did not cite {rule}")
    if "[Warning:" in answer:
        found.append("cited a rule it never found")
    for name, got in (("tickets", run["tickets"]), ("approvals", len(run["approvals"]))):
        if got != task.get(name, 0):
            found.append(f"{name}: expected {task.get(name, 0)}, got {got}")
    return found


def report(tasks, runs):
    done = [t for t in tasks if t["id"] in runs]
    failures = {t["id"]: check(t, runs[t["id"]]) for t in done}
    total, passed = Counter(t["type"] for t in done), Counter(t["type"] for t in done if not failures[t["id"]])
    used = [runs[t["id"]] for t in done]
    lines = ["# Agent evaluation: automatic checks", "",
             f"**{sum(passed.values())} of {len(done)} tasks passed.** These checks can miss a wrong answer: "
             "see FAILURES.md for the answers that were read.", "",
             "| Task type | Passed |", "|---|---|", *(f"| {k} | {passed[k]}/{n} |" for k, n in total.items()), "",
             f"Per task: {sum(r['seconds'] for r in used) / len(used):.0f} seconds, "
             f"{sum(r['model_calls'] for r in used) / len(used):.1f} model calls, "
             f"{sum(r['tokens'] for r in used) / len(used):.0f} tokens on average. "
             f"Most model calls in one task: {max(r['model_calls'] for r in used)} (limit {agent.MAX_MODEL_CALLS}).", "",
             "| Task | Type | Tools used | Result |", "|---|---|---|---|"]
    for t in done:
        why = "; ".join(failures[t["id"]]).replace("|", "\\|")
        lines.append(f"| {t['id']} | {t['type']} | {', '.join(runs[t['id']]['tools']) or 'none'} | {why or 'pass'} |")
    text = "\n".join(lines) + "\n"
    (RESULTS / "agent.md").write_text(text, encoding="utf-8")

    path, marks = RESULTS / "agent_answers.csv", {}
    if path.exists():  # keep your marks for answers that have not changed
        with open(path, newline="", encoding="utf-8-sig") as file:
            marks = {(r["id"], r["answer"]): r["your_mark"] for r in csv.DictReader(file)}
    with open(path, "w", newline="", encoding="utf-8-sig") as file:
        writer = csv.writer(file)
        writer.writerow(["id", "type", "student", "question", "expected", "answer", "auto_check", "your_mark"])
        for t in done:
            answer = runs[t["id"]]["answer"]
            writer.writerow([t["id"], t["type"], t["roll_no"], t["question"], t["expected"], answer,
                             "; ".join(failures[t["id"]]) or "pass", marks.get((t["id"], answer), "")])
    return text


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    parser.add_argument("--only", nargs="+", default=[], metavar="ID")
    parser.add_argument("--rescore", action="store_true")
    options = parser.parse_args()
    tasks = load_tasks()
    RESULTS.mkdir(exist_ok=True)
    runs = json.loads(RUNS.read_text(encoding="utf-8")) if RUNS.exists() and (
        options.only or options.rescore) else {}
    if not options.rescore:
        with tempfile.TemporaryDirectory() as folder:  # a fresh database, never your own
            db_path = Path(folder, "eval.db")
            import_file(DEFAULT_FILE, db_path)
            if wrong := wrong_facts(tasks, db_path):
                raise SystemExit(f"These tasks do not match the records: {', '.join(wrong)}")
            helper = agent.build_agent()
            for task in tasks:
                if options.only and task["id"] not in options.only:
                    continue
                runs[task["id"]] = run = run_task(helper, task, db_path)
                RUNS.write_text(json.dumps(runs, ensure_ascii=False, indent=1), encoding="utf-8")
                print(f"{task['id']} {run['seconds']}s: {'; '.join(check(task, run)) or 'pass'}", flush=True)
    print("\n" + report(tasks, runs))


if __name__ == "__main__":
    main()
