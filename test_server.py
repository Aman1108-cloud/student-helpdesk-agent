"""Backend tests with a scripted model."""
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage

import agent
import database
import server
from test_agent import ScriptedModel, call


class ServerTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.db = Path(folder.name, "test.db")
        with closing(database.connect(self.db)) as con, con:
            con.executemany("INSERT INTO students VALUES (?, ?, 'B.Tech CSE', 5, 'x@example.com')",
                            [("24CSE002", "Asha"), ("25CSE007", "Ravi")])
        for patcher in (patch("server.session_for", lambda c: agent.Session(c.roll_no, "2026-12-30", self.db)),
                        patch("agent.LOG_FILE", Path(folder.name, "log.jsonl"))):
            patcher.start()
            self.addCleanup(patcher.stop)
        server.chats.clear()
        self.client = TestClient(server.app)

    def script(self, *messages):
        built = agent.build_agent(ScriptedModel(messages=iter(messages)))
        patcher = patch("server.helper", lambda: built)
        patcher.start()
        self.addCleanup(patcher.stop)

    def login(self, client=None, roll="24CSE002"):
        client = client or self.client
        reply = client.post("/api/login", json={"roll_no": roll})
        client.headers["X-Chat-Id"] = reply.json().get("chat_id", "")
        return reply

    def tickets(self):
        with closing(database.connect_read_only(self.db)) as con:
            return [r[0] for r in con.execute("SELECT roll_no FROM tickets")]

    def test_needs_a_chosen_student(self):
        self.assertEqual(self.client.post("/api/ask", json={"text": "hi"}).status_code, 401)
        self.assertEqual(self.login(roll="24CSE999").status_code, 403)

    def test_browser_cannot_change_student(self):
        self.script(AIMessage("hi"))
        self.login()
        with patch("server.agent.start", return_value={"answer": "hi"}) as spy:
            self.client.post("/api/ask", json={"text": "hi", "roll_no": "25CSE007"})
        self.assertEqual(spy.call_args.args[2].roll_no, "24CSE002")

    def test_ticket_waits_for_a_yes(self):
        self.script(call("create_ticket", category="fees", summary="Call me"), AIMessage("Sent"))
        self.login()
        reply = self.client.post("/api/ask", json={"text": "ticket please"}).json()
        self.assertEqual(reply["approve"], [{"category": "fees", "summary": "Call me"}])
        self.assertEqual(self.tickets(), [])
        self.assertEqual(self.client.post("/api/ask", json={"text": "next"}).status_code, 409)
        self.assertEqual(self.client.post("/api/decide", json={"approve": [True]}).json()["answer"], "Sent")
        self.assertEqual(self.tickets(), ["24CSE002"])
        self.assertEqual(self.client.post("/api/decide", json={"approve": [True]}).status_code, 409)

    def test_another_visitor_cannot_approve_it(self):
        self.script(call("create_ticket", category="fees", summary="Call me"), AIMessage("You never asked for one"))
        self.login()
        self.client.post("/api/ask", json={"text": "ticket please"})
        stranger = TestClient(server.app)
        self.login(stranger, "25CSE007")
        self.assertEqual(stranger.post("/api/decide", json={"approve": [True]}).status_code, 409)
        reply = self.client.post("/api/decide", json={"approve": [False]}).json()
        self.assertEqual(reply["answer"], "No ticket was sent.")
        self.assertEqual(self.tickets(), [])

    def test_model_failure_is_explained_and_chat_recovers(self):
        self.script(AIMessage("fine now"))
        self.login()
        with patch("server.agent.start", side_effect=ConnectionError("secret detail")):
            failed = self.client.post("/api/ask", json={"text": "hi"})
        self.assertEqual(failed.status_code, 503)
        self.assertNotIn("secret", failed.text)
        self.assertEqual(self.client.post("/api/ask", json={"text": "hi"}).json()["answer"], "fine now")

    def test_limits(self):
        self.script(*[AIMessage("ok")] * 20)
        self.login()
        self.assertEqual(self.client.post("/api/ask", json={"text": "x" * 501}).status_code, 422)
        codes = [self.client.post("/api/ask", json={"text": "hi"}).status_code for _ in range(11)]
        self.assertEqual(codes, [200] * 10 + [429])

    def test_rule_text(self):
        with patch("server.rule_texts", return_value={"R 6.2": "Relaxation"}):
            self.assertEqual(self.client.get("/api/rules/R 6.2").json()["text"], "Relaxation")
            self.assertEqual(self.client.get("/api/rules/R 99").status_code, 404)


if __name__ == "__main__":
    unittest.main()
