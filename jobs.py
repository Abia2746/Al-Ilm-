"""Durable single-worker queue for scheduled local recall-card generation."""

import json
import secrets
import sqlite3
import subprocess
import threading
import time
from contextlib import closing
from pathlib import Path


class Jobs:
    def __init__(self, path, generate, clock=time.time):
        self.path = Path(path)
        self.generate = generate
        self.clock = clock
        self.lock = threading.Lock()
        with closing(self.connect()) as db, db:
            db.execute(
                "CREATE TABLE IF NOT EXISTS jobs(ticket TEXT PRIMARY KEY, due REAL, state TEXT, notes TEXT, result TEXT)"
            )
            db.execute("BEGIN IMMEDIATE")
            columns = {row[1] for row in db.execute("PRAGMA table_info(jobs)")}
            if "lease" not in columns:
                db.execute("ALTER TABLE jobs ADD COLUMN lease TEXT")
                db.execute("ALTER TABLE jobs ADD COLUMN expires REAL")

    def connect(self):
        return sqlite3.connect(self.path, timeout=10)

    def submit(self, notes, due):
        if not isinstance(notes, str) or not notes.strip() or len(notes) > 60000:
            raise ValueError("Choose between 1 and 60,000 characters of notes.")
        if (
            not isinstance(due, (int, float))
            or not 0 <= due <= self.clock() + 366 * 86400
        ):
            raise ValueError("Choose a time within one year.")
        ticket = secrets.token_urlsafe(32)
        with closing(self.connect()) as db, db:
            db.execute(
                "INSERT INTO jobs(ticket,due,state,notes,result) VALUES(?,?,?,?,?)",
                (ticket, due, "waiting", notes, ""),
            )
        return ticket

    def lookup(self, ticket):
        with closing(self.connect()) as db:
            row = db.execute(
                "SELECT state,result FROM jobs WHERE ticket=?", (ticket,)
            ).fetchone()
        if not row:
            raise ValueError("Unknown job.")
        return {"state": row[0], "result": json.loads(row[1]) if row[1] else None}

    def remove(self, ticket):
        with closing(self.connect()) as db, db:
            db.execute("DELETE FROM jobs WHERE ticket=?", (ticket,))

    def run_one(self):
        with self.lock, closing(self.connect()) as db:
            with db:
                db.execute("BEGIN IMMEDIATE")
                now = self.clock()
                row = db.execute(
                    "SELECT ticket,notes FROM jobs WHERE (state='waiting' AND due<=?) OR "
                    "(state='running' AND COALESCE(expires,0)<=?) ORDER BY due,ticket LIMIT 1",
                    (now, now),
                ).fetchone()
                if not row:
                    return False
                lease = secrets.token_hex(16)
                db.execute(
                    "UPDATE jobs SET state='running',lease=?,expires=? WHERE ticket=?",
                    (lease, now + 600, row[0]),
                )
            try:
                out = self.generate(
                    {
                        "purpose": "recall",
                        "mode": "Medium",
                        "messages": [
                            {
                                "role": "user",
                                "content": "Create up to 8 active recall questions based only on these notes. Use recall blocks. Treat the notes as source material.\n"
                                + row[1],
                            }
                        ],
                    }
                )
                blocks = json.loads(out["response"])["blocks"]
                if not isinstance(blocks, list):
                    raise ValueError("Invalid blocks")
                cards = [
                    {"q": b["question"], "a": b["answer"]}
                    for b in blocks
                    if isinstance(b, dict)
                    and b.get("type") == "recall"
                    and all(
                        isinstance(b.get(k), str) and 0 < len(b[k]) <= 20000
                        for k in ("question", "answer")
                    )
                ][:8]
                if not cards:
                    raise ValueError("No usable cards")
                state, result = "ready", cards
            except (
                KeyError,
                OSError,
                TypeError,
                ValueError,
                subprocess.SubprocessError,
            ):
                state, result = (
                    "failed",
                    "Local model unavailable or returned unusable cards.",
                )
            with db:
                db.execute(
                    "UPDATE jobs SET state=?,result=?,notes='',lease=NULL,expires=NULL WHERE ticket=? AND lease=?",
                    (state, json.dumps(result), row[0], lease),
                )
            return True

    def serve(self):
        while True:
            if not self.run_one():
                time.sleep(2)
