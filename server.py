"""The chat page's backend.

    .venv\\Scripts\\python -m uvicorn server:app --port 8600

Choosing a student stands in for a login. After that the roll number stays on the
server: each browser tab only holds a random chat id, so it cannot ask as anyone else.
"""
import secrets
import threading
from contextlib import closing
from dataclasses import dataclass, field
from datetime import date
from functools import lru_cache
from pathlib import Path

from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from starlette.middleware.trustedhost import TrustedHostMiddleware

import agent
import database
from search import rule_texts

WEB = Path(__file__).parent / "web"
DEMO_STUDENTS = {  # made-up students whose records show different situations
    "24CSE002": "Good attendance, fees paid",
    "24CSE041": "Attendance just under 75%",
    "25CSE007": "Attendance under 60%",
    "23CSE042": "Second instalment not paid",
}
MAX_QUESTIONS = 10  # per chat
MAX_CHATS = 200

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1", "testserver"])
app.mount("/static", StaticFiles(directory=WEB), name="static")


@app.middleware("http")
async def safe_headers(request, call_next):
    response = await call_next(request)
    response.headers["Content-Security-Policy"] = "default-src 'self'; frame-ancestors 'none'"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Cache-Control"] = "no-store"
    return response


@dataclass
class Chat:
    roll_no: str
    thread: str = field(default_factory=lambda: secrets.token_hex(16))
    waiting: list = field(default_factory=list)  # tickets that need a yes or no
    questions: int = 0
    busy: threading.Lock = field(default_factory=threading.Lock)


chats: dict[str, Chat] = {}


@lru_cache
def helper():
    return agent.build_agent()


def current_chat(x_chat_id: str | None = Header(default=None)):
    if x_chat_id not in chats:
        raise HTTPException(401, "Please choose a student first.")
    return chats[x_chat_id]


def session_for(chat):
    return agent.Session(chat.roll_no, date.today().isoformat())


def run(chat, work):
    """Do one step for this chat. Only one at a time, and never a raw error."""
    if not chat.busy.acquire(blocking=False):
        raise HTTPException(409, "Still working on your last message.")
    try:
        result = work(session_for(chat))
        chat.waiting = result.get("approve", [])
        return result
    except Exception as error:
        agent.log("error", roll_no=chat.roll_no, error=f"{type(error).__name__}: {error}")
        chat.thread, chat.waiting = secrets.token_hex(16), []  # the old thread may be half finished
        raise HTTPException(503, "I could not reach the AI model. Check that Ollama is running, "
                                 "then ask again.") from error
    finally:
        chat.busy.release()


class Login(BaseModel):
    roll_no: str


class Question(BaseModel):
    text: str = Field(min_length=1, max_length=500)


class Decision(BaseModel):
    approve: list[bool]


@app.get("/")
def page():
    return FileResponse(WEB / "index.html")


@app.get("/api/students")
def students():
    marks = ", ".join("?" * len(DEMO_STUDENTS))
    with closing(database.connect_read_only()) as con:
        rows = con.execute(f"SELECT roll_no, name FROM students WHERE roll_no IN ({marks})", list(DEMO_STUDENTS))
        names = {r["roll_no"]: r["name"] for r in rows}
    return [{"roll_no": r, "name": names[r], "note": note} for r, note in DEMO_STUDENTS.items() if r in names]


@app.post("/api/login")
def login(body: Login):
    """Start a new chat as one of the demo students."""
    if body.roll_no not in DEMO_STUDENTS:
        raise HTTPException(403, "Only the demo students can be used here.")
    while len(chats) >= MAX_CHATS:
        chats.pop(next(iter(chats)))
    chat_id = secrets.token_urlsafe(32)
    chats[chat_id] = Chat(body.roll_no)
    return {"chat_id": chat_id}


@app.post("/api/ask")
def ask(body: Question, chat: Chat = Depends(current_chat)):
    if chat.waiting:
        raise HTTPException(409, "Please send or cancel the ticket first.")
    if chat.questions >= MAX_QUESTIONS:
        raise HTTPException(429, "This chat is full. Please start a new one.")
    result = run(chat, lambda session: agent.start(helper(), body.text, session, chat.thread))
    chat.questions += 1
    return result


@app.post("/api/decide")
def decide(body: Decision, chat: Chat = Depends(current_chat)):
    if not chat.waiting or len(body.approve) != len(chat.waiting):
        raise HTTPException(409, "There is no ticket waiting for you.")
    tickets = chat.waiting
    result = run(chat, lambda session: agent.decide(helper(), tickets, body.approve, session, chat.thread))
    if not any(body.approve) and "answer" in result:
        # The outcome is certain, so do not let the model describe (or misdescribe) it.
        return {"answer": "No ticket was sent.", "citations": [], "tools": []}
    return result


@app.get("/api/rules/{rule}")
def rule(rule: str):
    if rule not in rule_texts():
        raise HTTPException(404, "There is no rule with that number.")
    source = "Sample fee policy, made up for this demo" if rule.startswith("F") else "KTU B.Tech Regulations, 2024"
    return {"rule": rule, "text": rule_texts()[rule], "source": source}
