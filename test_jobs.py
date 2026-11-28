import json
from pathlib import Path
import tempfile
import unittest
from jobs import Jobs


class ScheduledStudy(unittest.TestCase):
    def test_clock_restart_and_cleanup(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "jobs.db"

            def model(payload):
                self.assertIn("review material", payload["messages"][0]["content"])
                return {
                    "response": json.dumps(
                        {"blocks": [{"type": "recall", "question": "Q", "answer": "A"}]}
                    )
                }

            queue = Jobs(path, model, lambda: 1000)
            ticket = queue.submit("review material", 1010)
            self.assertFalse(queue.run_one())
            restarted = Jobs(path, model, lambda: 1011)
            self.assertTrue(restarted.run_one())
            self.assertEqual(
                restarted.lookup(ticket),
                {"state": "ready", "result": [{"q": "Q", "a": "A"}]},
            )
            self.assertFalse(restarted.run_one())
            restarted.remove(ticket)
            with self.assertRaises(ValueError):
                restarted.lookup(ticket)

    def test_failed_job_and_pending_cancel(self):
        with tempfile.TemporaryDirectory() as d:
            queue = Jobs(Path(d) / "db", lambda p: {"response": "{}"})
            ticket = queue.submit("Notes", 0)
            self.assertTrue(queue.run_one())
            self.assertEqual(queue.lookup(ticket)["state"], "failed")
            ticket = queue.submit("Notes", 0)
            queue.remove(ticket)
            self.assertFalse(queue.run_one())

    def test_overlapping_workers_and_expired_lease(self):
        import threading

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "queue"
            now = [100]
            started = threading.Event()
            resume = threading.Event()

            def cards(answer):
                return {
                    "response": json.dumps(
                        {
                            "blocks": [
                                {"type": "recall", "question": "Q", "answer": answer}
                            ]
                        }
                    )
                }

            def slow(_):
                started.set()
                resume.wait(timeout=10)
                return cards("stale")

            worker = Jobs(path, slow, lambda: now[0])
            ticket = worker.submit("notes", 0)
            running = threading.Thread(target=worker.run_one)
            running.start()
            try:
                self.assertTrue(started.wait(timeout=5))
                second = Jobs(path, lambda _: cards("recovered"), lambda: now[0])
                self.assertFalse(second.run_one())
                self.assertEqual(second.lookup(ticket)["state"], "running")
                now[0] += 601
                self.assertTrue(second.run_one())
            finally:
                resume.set()
                running.join()
            self.assertEqual(worker.lookup(ticket)["result"][0]["a"], "recovered")

    def test_legacy_interrupted_job_recovers(self):
        import sqlite3

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "queue"
            with sqlite3.connect(path) as db:
                db.execute(
                    "CREATE TABLE jobs(ticket TEXT PRIMARY KEY,due REAL,state TEXT,notes TEXT,result TEXT)"
                )
                db.execute("INSERT INTO jobs VALUES('t',0,'running','Notes','')")
            queue = Jobs(
                path,
                lambda _: {
                    "response": '{"blocks":[{"type":"recall","question":"Q","answer":"A"}]}'
                },
            )
            self.assertTrue(queue.run_one())
            self.assertEqual(queue.lookup("t")["state"], "ready")
