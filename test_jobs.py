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
