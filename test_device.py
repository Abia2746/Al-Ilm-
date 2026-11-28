import os
import threading
import unittest
from http.server import ThreadingHTTPServer
from pathlib import Path
from playwright.sync_api import sync_playwright
from server import Handler


@unittest.skipUnless(
    os.getenv("ALILM_DEVICE_GGUF"),
    "Choose a local GGUF and prepare the browser runtime.",
)
class DeviceChat(unittest.TestCase):
    def test_private_browser_inference(self):
        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            with sync_playwright() as pw:
                browser = (
                    pw.webkit.launch()
                    if os.getenv("ALILM_BROWSER") == "webkit"
                    else pw.chromium.launch(executable_path=os.getenv("ALILM_CHROMIUM"))
                )
                try:
                    page = browser.new_page(viewport={"width": 768, "height": 1024})
                    requests = []
                    page.on("request", lambda r: requests.append((r.method, r.url)))
                    page.goto("http://127.0.0.1:" + str(server.server_port))
                    page.get_by_role("button", name="Add files and tools").click()
                    page.get_by_role("button", name="Settings", exact=True).click()
                    page.get_by_label("Local GGUF model").set_input_files(
                        str(Path(os.environ["ALILM_DEVICE_GGUF"]).resolve())
                    )
                    page.get_by_role(
                        "button", name="Load device model", exact=True
                    ).click()
                    page.wait_for_function(
                        "!document.getElementById('status').textContent.includes('Loading')",
                        timeout=180000,
                    )
                    self.assertIn(
                        "Device model ready", page.get_by_role("status").text_content()
                    )
                    page.get_by_role("button", name="Close tool", exact=True).click()
                    page.get_by_label("Message", exact=True).fill(
                        "What is the capital of France? Give only the name."
                    )
                    page.get_by_role("button", name="Send to local model").click()
                    page.locator("article.assistant").get_by_text(
                        "Paris", exact=False
                    ).wait_for(timeout=180000)
                    self.assertFalse(any(method == "POST" for method, url in requests))
                    origin = "http://127.0.0.1:" + str(server.server_port) + "/"
                    external = [
                        url
                        for _, url in requests
                        if url.startswith(("http:", "https:"))
                        and not url.startswith(origin)
                    ]
                    self.assertEqual(external, [])
                finally:
                    browser.close()
        finally:
            server.shutdown()
            server.server_close()
