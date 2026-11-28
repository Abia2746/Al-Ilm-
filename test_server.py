import json
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import Request, urlopen
import threading
from http.server import ThreadingHTTPServer
from server import Handler, generate
from io import BytesIO
from reportlab.pdfgen.canvas import Canvas


class ServerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.url = "http://127.0.0.1:" + str(cls.server.server_port)

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def post(self, path, body, **headers):
        return urlopen(
            Request(
                self.url + path,
                data=body,
                headers={"Origin": self.url, "X-Al-Ilm": "workspace", **headers},
            )
        )

    def test_static(self):
        for name in (
            "/",
            "/workspace.mjs",
            "/style.css",
            "/engine.mjs",
            "/analysis-worker.mjs",
            "/academic.mjs",
        ):
            with urlopen(self.url + name) as res:
                self.assertEqual(res.status, 200)

    def test_origin(self):
        with self.assertRaises(HTTPError) as exc:
            self.post("/api/chat", b"{}", Origin="http://outside.example")
        self.assertEqual(exc.exception.code, 403)

    def test_rebinding(self):
        with self.assertRaises(HTTPError):
            self.post("/api/chat", b"{}", Host="other.example")

    def test_pdf(self):
        stream = BytesIO()
        c = Canvas(stream)
        c.drawString(80, 720, "01 Explain memory. [4 marks]")
        c.save()
        with self.post("/api/pdf", stream.getvalue()) as res:
            self.assertIn("01 Explain memory.", json.load(res)["text"])

    def test_model_routing(self):
        def fixture(path, payload=None):
            if path == "tags":
                return {
                    "models": [
                        {"name": "small", "size": 1},
                        {"name": "large", "size": 10},
                        {"name": "remote-cloud", "size": 30},
                    ]
                }
            if path == "show":
                return {}
            self.assertEqual(payload["options"]["num_predict"], 4096)
            return {"message": {"content": '{"blocks":[]}'}}

        with patch("server.ollama", side_effect=fixture):
            self.assertEqual(
                generate(
                    {
                        "messages": [{"role": "user", "content": "x"}],
                        "mode": "Extra High",
                    }
                )["model"],
                "large",
            )

    def test_remote_model_denied(self):
        with patch(
            "server.ollama",
            side_effect=[
                {"models": [{"name": "alias"}]},
                {"remote_host": "remote.example"},
            ],
        ):
            with self.assertRaises(ValueError):
                generate(
                    {"messages": [{"role": "user", "content": "x"}], "mode": "High"}
                )


class PrivateHTTPS(unittest.TestCase):
    def test_private_session(self):
        import base64
        import ssl
        import subprocess
        import tempfile
        from pathlib import Path
        from server import private_server

        with tempfile.TemporaryDirectory() as tmp:
            key = str(Path(tmp) / "key.pem")
            cert = str(Path(tmp) / "cert.pem")
            subprocess.run(
                [
                    "openssl",
                    "req",
                    "-x509",
                    "-newkey",
                    "rsa:2048",
                    "-nodes",
                    "-subj",
                    "/CN=127.0.0.1",
                    "-addext",
                    "subjectAltName=IP:127.0.0.1",
                    "-days",
                    "1",
                    "-keyout",
                    key,
                    "-out",
                    cert,
                ],
                check=True,
                capture_output=True,
            )
            server, pw = private_server("127.0.0.1", 0, cert, key)
            threading.Thread(target=server.serve_forever, daemon=True).start()
            try:
                url = "https://127.0.0.1:" + str(server.server_port)
                ctx = ssl.create_default_context(cafile=cert)
                with self.assertRaises(HTTPError) as exc:
                    urlopen(url, context=ctx)
                self.assertEqual(exc.exception.code, 401)
                h = {
                    "Authorization": "Basic "
                    + base64.b64encode(("alilm:" + pw).encode()).decode()
                }
                with urlopen(Request(url, headers=h), context=ctx) as response:
                    self.assertEqual(response.status, 200)
            finally:
                server.shutdown()
                server.server_close()


class ScanImport(unittest.TestCase):
    def test_scanned_pdf_range(self):
        from reportlab.lib.utils import ImageReader
        from test_media_coding import sample
        from documents import extract_pdf

        stream = BytesIO()
        c = Canvas(stream)
        c.drawString(60, 700, "Front page")
        c.showPage()
        c.drawImage(ImageReader(BytesIO(sample())), 50, 650, width=490, height=85)
        c.save()
        with self.assertRaises(ValueError):
            extract_pdf(stream.getvalue(), 2)
        out = extract_pdf(stream.getvalue(), 2, scan=True)
        self.assertEqual((out["first"], out["last"], out["pages"]), (2, 2, 2))
        self.assertIn("Memory and recall", out["text"])


class MarkedOptionPDF(unittest.TestCase):
    def test_explicit_blue_labels(self):
        from documents import extract_pdf

        stream = BytesIO()
        c = Canvas(stream)
        for line, color, y in [
            ("1. Which one?", False, 700),
            ("A) One", False, 680),
            ("B) Two", True, 660),
            ("C) Three", False, 640),
        ]:
            c.setFillColorRGB(0, 0, int(color))
            c.drawString(50, y, line)
        c.save()
        self.assertEqual(
            extract_pdf(stream.getvalue(), blue_key=True)["blueChoices"],
            [{"page": 1, "id": "1", "option": "B"}],
        )
