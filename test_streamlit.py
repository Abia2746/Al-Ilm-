"""Exercise the real Streamlit entry point at ALILM_STREAMLIT_URL."""

import os
import unittest
from playwright.sync_api import sync_playwright
from docx import Document


@unittest.skipUnless(
    os.getenv("ALILM_STREAMLIT_URL"), "Start Streamlit and supply its URL."
)
class CloudBrowser(unittest.TestCase):
    def test_tablet_composer_and_draft(self):
        with sync_playwright() as pw:
            browser = (
                pw.webkit.launch()
                if os.getenv("ALILM_BROWSER") == "webkit"
                else pw.chromium.launch(executable_path=os.getenv("ALILM_CHROMIUM"))
            )
            try:
                for width, height in [(1024, 620), (820, 1100)]:
                    for scheme in ["dark", "light"]:
                        with self.subTest(width=width, scheme=scheme):
                            page = browser.new_page(
                                viewport={"width": width, "height": height},
                                has_touch=True,
                                color_scheme=scheme,
                            )
                            page.goto(os.environ["ALILM_STREAMLIT_URL"])
                            frame = page.frame_locator("iframe").first
                            field = frame.get_by_label("Message", exact=True)
                            field.wait_for()
                            plus = frame.get_by_role(
                                "button", name="Add files and tools"
                            )
                            send = frame.get_by_role(
                                "button", name="Send to local model"
                            )
                            for control in (field, plus, send):
                                box = control.bounding_box()
                                self.assertGreaterEqual(box["y"], 0)
                                self.assertLessEqual(box["y"] + box["height"], height)
                                self.assertLessEqual(box["x"] + box["width"], width)
                            self.assertFalse(
                                frame.get_by_label("Conversation title").is_visible()
                            )
                            if (
                                width == 1024
                                and scheme == "dark"
                                and os.getenv("ALILM_CAPTURE")
                            ):
                                page.screenshot(path=os.environ["ALILM_CAPTURE"])
                            field.fill("Explain retrieval practice")
                            plus.click()
                            page.keyboard.press("Escape")
                            self.assertFalse(frame.get_by_role("dialog").is_visible())
                            plus.click()
                            frame.get_by_role("button", name="Work", exact=True).click()
                            self.assertEqual(
                                frame.get_by_label(
                                    "Research or revision question"
                                ).input_value(),
                                field.input_value(),
                            )
                            frame.get_by_role("button", name="Close tool").click()
                            self.assertEqual(
                                field.input_value(), "Explain retrieval practice"
                            )
                            self.assertTrue(
                                field.evaluate("e => e === document.activeElement")
                            )
                            page.close()
            finally:
                browser.close()

    def test_workspace_and_cloud_file_roundtrip(self):
        with sync_playwright() as pw:
            browser = (
                pw.webkit.launch()
                if os.getenv("ALILM_BROWSER") == "webkit"
                else pw.chromium.launch(executable_path=os.getenv("ALILM_CHROMIUM"))
            )
            try:
                page = browser.new_page(
                    viewport={"width": 820, "height": 1180}, has_touch=True
                )
                page.on("dialog", lambda dialog: dialog.accept())
                page.goto(os.environ["ALILM_STREAMLIT_URL"])
                frame = page.frame_locator("iframe").first
                frame.get_by_label("Message", exact=True).wait_for()
                frame.get_by_role("button", name="Add files and tools").click()
                frame.get_by_role("button", name="Artifacts", exact=True).click()
                frame.get_by_label("Document title", exact=True).fill("Cloud revision")
                frame.get_by_label("Document text", exact=True).fill(
                    "Review retrieval practice."
                )
                with page.expect_download(timeout=35000) as captured:
                    frame.get_by_role("button", name="Download Office file").click()
                self.assertEqual(
                    Document(captured.value.path()).paragraphs[0].text, "Cloud revision"
                )
                page.reload()
                frame.get_by_role("button", name="Add files and tools").click()
                frame.get_by_role("button", name="Artifacts", exact=True).click()
                self.assertEqual(
                    frame.get_by_label("Document text", exact=True).input_value(),
                    "Review retrieval practice.",
                )
            finally:
                browser.close()

    @unittest.skipUnless(
        os.getenv("ALILM_DEVICE_GGUF"),
        "Select local GGUF weights for a live browser inference check.",
    )
    def test_real_browser_inference(self):
        from pathlib import Path

        with sync_playwright() as pw:
            browser = (
                pw.webkit.launch()
                if os.getenv("ALILM_BROWSER") == "webkit"
                else pw.chromium.launch(executable_path=os.getenv("ALILM_CHROMIUM"))
            )
            try:
                page = browser.new_page(viewport={"width": 820, "height": 1180})
                page.goto(os.environ["ALILM_STREAMLIT_URL"])
                frame = page.frame_locator("iframe").first
                frame.get_by_role("button", name="Add files and tools").click()
                frame.get_by_role("button", name="Settings", exact=True).click()
                frame.get_by_label("Local GGUF model").set_input_files(
                    str(Path(os.environ["ALILM_DEVICE_GGUF"]).resolve())
                )
                frame.get_by_role(
                    "button", name="Load device model", exact=True
                ).click()
                frame.get_by_role("status").get_by_text(
                    "Device model ready", exact=False
                ).wait_for(timeout=180000)
                frame.get_by_role("button", name="Close tool", exact=True).click()
                frame.get_by_label("Message", exact=True).fill(
                    "What is the capital of France? Give only the name."
                )
                frame.get_by_role("button", name="Send to local model").click()
                frame.locator("article.assistant").get_by_text(
                    "Paris", exact=False
                ).wait_for(timeout=180000)
            finally:
                browser.close()

    def test_work_uses_selected_memory_and_persists_output(self):
        with sync_playwright() as pw:
            browser = (
                pw.webkit.launch()
                if os.getenv("ALILM_BROWSER") == "webkit"
                else pw.chromium.launch(executable_path=os.getenv("ALILM_CHROMIUM"))
            )
            try:
                page = browser.new_page()
                page.goto(os.environ["ALILM_STREAMLIT_URL"])
                frame = page.frame_locator("iframe").first
                frame.get_by_role("button", name="Add files and tools").click()
                frame.get_by_role("button", name="Notebook", exact=True).click()
                frame.get_by_label("New note").fill(
                    "Retrieval practice involves recalling material."
                )
                frame.get_by_role("button", name="Save note", exact=True).click()
                frame.get_by_role("button", name="Add files and tools").click()
                frame.get_by_role("button", name="Work", exact=True).click()
                frame.get_by_label("Research or revision question").fill("Retrieval")
                frame.get_by_label("Notebook memory").select_option(index=1)
                frame.get_by_role("button", name="Start work").click()
                page.reload()
                frame.get_by_role("button", name="Add files and tools").click()
                frame.get_by_role("button", name="Work", exact=True).click()
                frame.get_by_role("button", name="Open finished page").click()
                body = frame.get_by_label("Document text").input_value()
                self.assertIn("Notebook entry 1", body)
                self.assertIn("Retrieval practice involves recalling material.", body)
            finally:
                browser.close()
