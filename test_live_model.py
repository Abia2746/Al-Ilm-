"""Opt-in runs with the user's existing local text model, outside the unit suite."""

import json
import os
from pathlib import Path
import tempfile
import threading
import unittest
from urllib.request import Request, urlopen
from http.server import ThreadingHTTPServer
from playwright.sync_api import sync_playwright

from coding import git, propose
from jobs import Jobs
from server import Handler, generate


@unittest.skipUnless(
    os.getenv("ALILM_GGUF"),
    "Set ALILM_GGUF to a local model for live inference checks.",
)
class LiveModel(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.url = "http://127.0.0.1:" + str(cls.server.server_port)

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def post(self, path, request):
        req = Request(
            self.url + path,
            data=json.dumps(request).encode(),
            headers={
                "X-Al-Ilm": "workspace",
                "Origin": self.url,
                "Content-Type": "application/json",
            },
        )
        with urlopen(req, timeout=250) as res:
            return json.load(res)

    def test_chat_on_browser(self):
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=os.getenv("ALILM_CHROMIUM"))
            try:
                page = browser.new_page(
                    viewport={"width": 768, "height": 1024}, has_touch=True
                )
                page.goto(self.url)
                page.get_by_label("Message", exact=True).fill(
                    "What is the capital of France? Give only the name."
                )
                page.get_by_role("button", name="Send to local model").click()
                page.locator("article").last.get_by_text("Paris", exact=False).wait_for(
                    timeout=240000
                )
                self.assertTrue(
                    page.get_by_role("button", name="Send to local model").is_enabled()
                )
            finally:
                browser.close()

    def test_cited_findings(self):
        text = "The seminar moved from Tuesday to Thursday."
        result = self.post(
            "/api/research",
            {
                "request": {
                    "query": "When is the seminar?",
                    "passages": [{"source": 1, "text": text}],
                }
            },
        )
        findings = json.loads(result["response"])["findings"]
        self.assertTrue(findings)
        for f in findings:
            self.assertEqual(f["source"], 1)
            self.assertTrue(f["quote"])
            self.assertIn(f["quote"], text)

    def test_examiner_quotes(self):
        text = "Award credit for describing a temporary store."
        result = self.post(
            "/api/examiner",
            {
                "request": {
                    "question": "Describe short-term memory.",
                    "answer": "It stores information temporarily.",
                    "passages": [{"source": 1, "text": text}],
                }
            },
        )
        findings = json.loads(result["response"])["findings"]
        self.assertTrue(findings)
        for f in findings:
            self.assertEqual(f["source"], 1)
            self.assertTrue(f["quote"])
            self.assertIn(f["quote"], text)

    def test_build(self):
        app = self.post(
            "/api/build",
            {"prompt": "Create one packing checklist containing a pen and notebook."},
        )["app"]
        self.assertTrue(app["sections"])
        self.assertIn(app["sections"][0]["kind"], ("checklist", "notes", "recall"))

    def test_diagram(self):
        diagram = self.post(
            "/api/diagram",
            {
                "prompt": "Study process: encode the material, store it in memory, then retrieve it."
            },
        )["diagram"]
        self.assertTrue(2 <= len(diagram["stages"]) <= 6)
        self.assertTrue(
            all(isinstance(s, str) and s.strip() for s in diagram["stages"])
        )

    def test_generated_card(self):
        with tempfile.TemporaryDirectory() as d:
            queue = Jobs(Path(d) / "jobs", generate)
            ticket = queue.submit(
                "The capital of France is Paris. Paris is on the Seine.", 0
            )
            self.assertTrue(queue.run_one())
            out = queue.lookup(ticket)
            self.assertEqual(out["state"], "ready")
            self.assertTrue(out["result"][0]["a"])

    def test_generated_patch(self):
        with tempfile.TemporaryDirectory() as d:
            git(d, "init", "-q")
            git(d, "remote", "add", "origin", "https://github.com/Abia2746/Al-Ilm-.git")
            p = Path(d) / "readme.md"
            p.write_text("Blue\n")
            git(d, "add", "readme.md")
            patch = propose(
                d,
                "readme.md",
                "Change Blue to Green. Only the word Green should remain.",
            )
            self.assertIn("+Green", patch)
            self.assertEqual(p.read_text(), "Blue\n")

    def test_coordinated_changes(self):
        with tempfile.TemporaryDirectory() as d:
            git(d, "init", "-q")
            git(d, "remote", "add", "origin", "git@github.com:Abia2746/Al-Ilm-.git")
            files = ["label.md", "summary.md"]
            for f in files:
                (Path(d) / f).write_text("Blue\n")
            git(d, "add", ".")
            changes = propose(
                d,
                files,
                "In both files replace the only word Blue with Green. Each file must contain only Green.",
            )
            git(d, "apply", "-", stdin=changes)
            self.assertEqual(
                [(Path(d) / f).read_text().strip() for f in files], ["Green", "Green"]
            )
