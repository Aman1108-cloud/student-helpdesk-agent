# Student Helpdesk Agent

An agent that will answer student questions from two sources, college rules
(document search) and student records (SQL), and cite where each answer came from.

Built with Python, SQL, JavaScript, FastAPI, LangChain and local Ollama models.

**Status: stage 5 of 5, not finished.** The import, document search, agent,
agent evaluation and chat page work. Still to do: 22 of the 30 document-search
questions, a results dashboard and deployment.

## Results so far

| Agent, automatic checks | Before fixes | After fixes |
|---|---|---|
| All 26 tasks | 20 | 26 |
| Tickets created without approval | 0 | 0 |

**Biggest failure found:** for a student with both low attendance and unpaid fees,
the agent misquoted a rule and missed that the Principal can make an exception. It
also quoted a fine of Rs. 2,000 when the answer was Rs. 250. Both came from letting
the model do arithmetic and compare limits, so Python does that now.

The fixes were made after seeing these tasks, so expect a lower score on new
questions. See the [failure log](results/FAILURES.md).

| Document search, first 8 questions | Right passage in top 5 |
|---|---|
| Fixed 800-character pieces | 4 of 7 |
| One piece per rule | 7 of 7 |

One of the 8 has no answer in the rules, so it is not counted in the search score.

All student records are made up. The rules are the public
[KTU B.Tech Regulations 2024](http://me.cet.ac.in/downloads/26-09-2025/B.Tech%20Academic%20Regulations%20KTU%202024%20Scheme.pdf),
plus a short fee policy written for this demo (`data/rules/sample_fee_policy.md`).
This project is not connected to KTU, and its answers are not official.

## Run it

You need [Ollama](https://ollama.com). The models run on your own computer, so
there is no API key and no cost.

```powershell
ollama pull nomic-embed-text
ollama pull qwen3.5:4b
py -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python make_sample_data.py
.venv\Scripts\python import_data.py
.venv\Scripts\python get_rulebook.py
.venv\Scripts\python build_index.py
.venv\Scripts\python answer.py "How much attendance do I need?"
.venv\Scripts\python -m uvicorn server:app --port 8600
```

Then open http://localhost:8600. To chat in the terminal instead, run
`.venv\Scripts\python agent.py --as 24CSE002`.

## Student records (SQL)

`import_data.py` cleans a messy Excel file with Pandas and saves it to SQLite:

- Running it twice makes no duplicates.
- Bad rows go to `rejected_rows` with a reason.
- If the file cannot be read, the old data stays as it was.
- A row that disappears from the Excel file is **not** deleted from the database.

## Document search (RAG)

1. `read_rules.py` reads the PDF's table layout. Plain text extraction puts some
   rule numbers in the middle of their own text, which makes citations wrong.
2. `chunking.py` cuts the rules two ways: `fixed` (800-character windows) and
   `by_rule` (one passage per rule).
3. `build_index.py` turns each passage into a vector.
4. `search.py` finds the closest passages with LangChain's in-memory vector store.
   With under 300 passages there is no need for a separate vector database.
5. `answer.py` answers from the top 5 passages. A citation to a rule the model
   was not shown is removed, and an answer with no valid citation is refused.

## The agent

`agent.py` uses LangChain's `create_agent`. The model picks from six tools: one
searches the rules, four read the student's record and one creates a ticket.

- **Privacy:** the tools get the roll number from the program, not the model, so
  no question can open another student's record. `--as` stands in for a login.
- **Decisions in code:** `policy.py` checks exam limits and works out fines. Tests
  confirm that its numbers match the rule documents.
- **Fixed SQL:** the model runs saved, read-only queries. It never writes SQL.
- **Approval:** a ticket is saved only after a person types yes.
- **Limits:** at most 6 model calls, 8 tool calls and 1 ticket per question.
- **Citations:** a rule number that no tool returned gets a warning, and an answer
  from a rule search with no rule number is asked for again once.
- **Planted text:** passages that try to give the model orders are removed. This is a
  simple phrase filter, not full protection.
- **Log:** questions, tool calls, approvals and answers go to `logs/agent.jsonl`.

## The chat page

`server.py` is a FastAPI backend, and `web/` is plain HTML, CSS and JavaScript.

- Choosing a demo student stands in for a login. There is no real one, so this
  must not be used with real records.
- Clicking a citation opens the full rule, so a student can check the answer.
- A ticket appears as a card and is saved only after "Send ticket" is pressed.
- Model text is added to the page as text, never as HTML.

## Evaluation

```powershell
.venv\Scripts\python evaluate.py
.venv\Scripts\python evaluate.py --answers
```

The first measures search only. The second also asks the chat model and writes
`results/answers.csv`, where a person marks each answer. The automatic checks
look for key facts and citations; they cannot prove an answer is right.

`evaluate_agent.py` runs the agent on the 26 tasks in `eval/agent_tasks.json`,
including attacks, on a temporary database. Use `--only t12` to repeat one task.

## Tests

```powershell
.venv\Scripts\python -m unittest
.venv\Scripts\python check_queries.py
```

## Plan

1. Excel import, database and SQL queries (built)
2. Document search, 30 test questions, two chunking strategies compared (8 of 30 questions written)
3. The agent: tools, call log, step limit, approval before creating a ticket (built)
4. 26 agent tasks, including attacks, with a published failure log (done)
5. Chat page (built), results dashboard and deployment
