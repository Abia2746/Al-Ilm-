"""Run with Playwright Python and system Chromium. Uses a temporary browser profile."""

import os
import threading
import unittest
from http.server import ThreadingHTTPServer
from playwright.sync_api import sync_playwright
from server import Handler


class WorkspaceBrowser(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.http = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=cls.http.serve_forever, daemon=True).start()
        cls.pw = sync_playwright().start()
        if os.getenv("ALILM_BROWSER") == "webkit":
            cls.browser = cls.pw.webkit.launch()
        else:
            cls.browser = cls.pw.chromium.launch(
                executable_path=os.getenv("ALILM_CHROMIUM"), args=["--no-sandbox"]
            )

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.pw.stop()
        cls.http.shutdown()
        cls.http.server_close()

    def setUp(self):
        self.page = self.browser.new_page(
            viewport={"width": 768, "height": 1024}, has_touch=True
        )
        self.page.goto("http://127.0.0.1:" + str(self.http.server_port))
        self.page.get_by_label("Message", exact=True).wait_for()

    def tearDown(self):
        self.page.close()

    def click(self, name):
        if name in {
            "Work",
            "Past papers",
            "Source research",
            "Active recall",
            "Notebook",
            "Tasks",
            "Data analysis",
            "Coding",
            "Reading pane",
            "Voice",
            "Images",
            "Artifacts",
            "Settings",
            "Attach a document",
        }:
            self.page.get_by_role("button", name="Add files and tools").click()
        if name == "New project":
            self.click("Conversation history")
        if name == "Chat":
            name = "Close tool"
        self.page.get_by_role("button", name=name, exact=True).click()

    def fill(self, name, value):
        self.page.get_by_label(name, exact=True).fill(value)

    def test_papers(self):
        self.click("Past papers")
        for name, value in [
            ("Paper code and session", "Example paper"),
            ("Year", "2025"),
            ("Question paper text", "01 Explain memory. [4 marks]"),
            ("Corresponding mark scheme text", "01 Credit relevant theory."),
        ]:
            self.fill(name, value)
        self.click("Index paper")
        self.page.get_by_text("Practise and compare").click()
        self.page.get_by_text("View matched criteria").click()
        self.page.get_by_text("Credit relevant theory.", exact=True).wait_for()
        self.page.reload()
        self.click("Past papers")
        self.page.get_by_role("heading", name="Memory", exact=True).wait_for()
        self.click("Discuss in chat")
        draft = self.page.get_by_label("Message", exact=True).input_value()
        self.assertIn("Explain memory", draft)
        self.assertIn("Example paper", draft)
        self.assertNotIn("Credit relevant theory", draft)
        self.click("Past papers")
        self.fill("Filter by topic, year, marks or paper code", "1999")
        self.assertEqual(self.page.locator("article").count(), 0)

    def test_filtered_practice_downloads(self):
        self.click("Past papers")
        self.fill("Paper code and session", "Practice fixture")
        self.fill("Year", "2025")
        self.fill(
            "Question paper text",
            "01 Explain memory. [4 marks]\n02 Outline attachment. [2 marks]",
        )
        self.fill(
            "Corresponding mark scheme text",
            "01 Credit retrieval.\n02 Credit proximity.",
        )
        self.click("Index paper")
        self.page.get_by_label("Filter marks").select_option("4")
        self.page.get_by_text("1 matching question", exact=True).wait_for()
        for button, expected, absent in [
            ("Download practice paper", "Explain memory.", "Credit retrieval."),
            ("Download self-mark sheet", "Credit retrieval.", "Credit proximity."),
        ]:
            with self.page.expect_download() as captured:
                self.click(button)
            content = captured.value.path().read_text()
            self.assertIn(expected, content)
            self.assertNotIn(absent, content)
            self.assertIn("Practice fixture · 2025 · Q01", content)
        self.page.get_by_label("Attempt status").select_option("Unanswered")
        self.page.get_by_text("Practise and compare").click()
        self.fill("Your answer", "Retrieval from storage.")
        self.click("Save answer")
        self.page.get_by_text("0 matching questions", exact=True).wait_for()
        self.page.get_by_label("Attempt status").select_option("Answered")
        self.page.get_by_text("1 matching question", exact=True).wait_for()

    def test_worker(self):
        self.click("Data analysis")
        self.fill("CSV with a header row", "score,label\n1,a\n5,b")
        self.click("Analyse columns")
        self.page.get_by_role("cell", name="3", exact=True).first.wait_for()
        self.page.get_by_text("Missing values and quartiles").click()
        self.page.get_by_role("columnheader", name="Median").wait_for()
        with self.page.expect_download() as capture:
            self.click("Download analysis")
        import json

        result = json.loads(capture.value.path().read_text())
        self.assertEqual(result["profiles"][0]["median"], 3)
        self.assertEqual(result["profiles"][0]["q1"], 2)

    def test_recall_export(self):
        self.click("Active recall")
        self.fill("Question", "Explain retrieval")
        self.fill("Reference answer", "Accessing memory")
        self.click("Create card")
        self.page.get_by_text("Compare with reference").click()
        self.click("Recalled")
        self.page.get_by_text("0 due · 1 cards").wait_for()
        self.click("Artifacts")
        with self.page.expect_download() as download:
            self.click("Build recall app")
        self.assertIn("Accessing memory", download.value.path().read_text())

    def test_project_isolation_and_legacy(self):
        self.page.evaluate(
            "localStorage.setItem('alilm-v1',JSON.stringify({notes:['Original note'],cards:[]}))"
        )
        self.page.reload()
        self.click("Notebook")
        self.assertEqual(
            self.page.get_by_label("Note 1", exact=True).input_value(), "Original note"
        )
        self.page.once("dialog", lambda d: d.accept("Revision"))
        self.click("New project")
        self.assertEqual(self.page.locator("article").count(), 0)
        self.click("Conversation history")
        self.page.get_by_label("Project", exact=True).select_option("0")
        self.fill("Note 1", "Edited")
        self.click("Save edit")
        self.page.reload()
        self.click("Notebook")
        self.assertEqual(self.page.get_by_label("Note 1").input_value(), "Edited")

    def test_chat_failure(self):
        self.page.route(
            "**/api/chat",
            lambda r: r.fulfill(
                status=400,
                content_type="application/json",
                body='{"error":"No local model"}',
            ),
        )
        self.fill("Message", "Hello")
        self.click("Send to local model")
        self.page.get_by_role("status").get_by_text("No local model").wait_for()
        self.assertEqual(
            self.page.get_by_label("Message", exact=True).input_value(), "Hello"
        )

    def test_local_research(self):
        self.click("Source research")
        self.fill("Source title or URL", "Lecture")
        self.fill("Source text", "Introduction\nMemory is the topic.")
        self.click("Save source")
        self.fill("Search source passages", "memory")
        self.click("Find evidence")
        self.page.get_by_text("Lecture · line 2", exact=True).wait_for()

    def test_scholarly_source_saved_and_cited(self):
        import json

        self.click("Source research")
        self.page.get_by_text("Find public sources").click()
        self.page.route(
            "https://api.crossref.org/works?*",
            lambda route: route.fulfill(
                content_type="application/json",
                headers={"Access-Control-Allow-Origin": "*"},
                body=json.dumps(
                    {
                        "message": {
                            "items": [
                                {
                                    "DOI": "10.1234/example",
                                    "title": ["Fixture study"],
                                    "abstract": "<jats:p>Spacing separates retrieval attempts.</jats:p>",
                                }
                            ]
                        }
                    }
                ),
            ),
        )
        self.fill("Crossref search terms", "spacing")
        self.click("Find scholarly abstracts")
        self.click("Save abstract")
        self.page.reload()
        self.click("Source research")
        self.fill("Search source passages", "retrieval")
        self.click("Find evidence")
        self.assertEqual(
            self.page.get_by_role("link", name="Open cited source").get_attribute(
                "href"
            ),
            "https://doi.org/10.1234/example",
        )
        self.page.get_by_text("Fixture study · line 1").wait_for()

    def test_responsive_width(self):
        for width in [390, 768, 1024]:
            self.page.set_viewport_size({"width": width, "height": 900})
            self.assertLessEqual(
                self.page.evaluate("document.documentElement.scrollWidth"), width
            )

    def test_response_and_project_context(self):
        import json

        self.click("Notebook")
        self.fill("New note", "Private memory")
        self.click("Save note")
        self.click("Settings")
        self.fill("Assistant instructions for this project", "Use short paragraphs")
        self.click("Save instructions")
        self.click("Chat")
        payloads = []

        def model(route):
            payloads.append(route.request.post_data_json)
            blocks = [
                {"type": "paragraph", "text": r"**Fixture** answer $x^2=\frac{1}{4}$"},
                {
                    "type": "recall",
                    "question": "Recall prompt",
                    "answer": "Revealed text",
                },
            ]
            route.fulfill(
                content_type="application/json",
                body=json.dumps(
                    {"model": "fixture", "response": json.dumps({"blocks": blocks})}
                ),
            )

        self.page.route("**/api/chat", model)
        self.fill("Message", "Hello")
        self.click("Send to local model")
        self.page.get_by_text("Recall prompt", exact=True).click()
        self.page.get_by_text("Revealed text").wait_for()
        self.assertEqual(self.page.locator("math mfrac").first.text_content(), "14")
        self.assertEqual(self.page.locator("math msup").first.text_content(), "x2")
        self.assertNotIn("Private memory", payloads[0]["messages"][-1]["content"])
        self.assertIn("Use short paragraphs", payloads[0]["messages"][-1]["content"])
        self.click("Chat options")
        self.page.get_by_label("Project notes").select_option(
            label="Include notes with this message"
        )
        self.click("Close chat settings")
        self.fill("Message", "Follow up")
        self.click("Send to local model")
        self.page.get_by_text("Follow up", exact=True).wait_for()
        self.assertIn("Private memory", payloads[-1]["messages"][-1]["content"])

    def test_reading_session(self):
        self.click("Reading pane")
        self.fill("Offline document text", "# Revision\nQuestion || Visible answer")
        self.page.get_by_label("Allow expand answers").check()
        self.click("Open scoped reading session")
        self.page.frame_locator("iframe").get_by_text("Question", exact=True).wait_for()
        self.click("Expand answers")
        self.page.frame_locator("iframe").get_by_text("Visible answer").wait_for()
        self.assertEqual(self.page.get_by_role("button", name="Next screen").count(), 0)
        self.click("Revoke session")
        self.assertEqual(self.page.locator("iframe").count(), 0)

    def test_scheduled_calendar(self):
        self.click("Tasks")
        self.fill("Task", "Exam prep")
        self.fill("Due", "2020-01-01T12:30")
        self.click("Schedule")
        self.page.get_by_role("status").get_by_text("Due now · Exam prep").wait_for()
        with self.page.expect_download() as item:
            self.click("Export calendar event")
        self.assertIn("BEGIN:VALARM", item.value.path().read_text())
        self.click("Complete")
        self.page.get_by_text("Completed ·", exact=False).wait_for()

    def test_markdown_and_clear(self):
        self.click("Artifacts")
        self.fill("Document title", "Revision")
        self.fill("Document text", "My notes")
        with self.page.expect_download() as item:
            self.click("Download Markdown")
        self.assertEqual(item.value.path().read_text(), "# Revision\n\nMy notes\n")
        self.click("Notebook")
        self.fill("New note", "Temporary")
        self.click("Save note")
        self.click("Settings")
        self.page.once("dialog", lambda d: d.accept())
        self.click("Delete local data")
        self.page.reload()
        self.click("Notebook")
        self.assertEqual(self.page.locator("article").count(), 0)

    def test_offline_notes(self):
        offline_host = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=offline_host.serve_forever, daemon=True).start()
        self.addCleanup(offline_host.server_close)
        self.addCleanup(offline_host.shutdown)
        self.page.goto("http://127.0.0.1:" + str(offline_host.server_port))
        self.click("Settings")
        self.click("Enable offline workspace")
        self.page.get_by_role("status").get_by_text(
            "Workspace available offline.", exact=False
        ).wait_for(timeout=30000)
        self.page.reload()
        self.click("Notebook")
        self.fill("New note", "Offline revision")
        self.click("Save note")
        self.page.wait_for_function("!!navigator.serviceWorker.controller")
        offline_host.shutdown()
        offline_host.server_close()
        self.page.reload()
        self.click("Notebook")
        self.assertEqual(
            self.page.get_by_label("Note 1").input_value(), "Offline revision"
        )

    def test_saved_conversations(self):
        import json

        reply = {
            "model": "test",
            "response": json.dumps(
                {"blocks": [{"type": "paragraph", "text": "A response"}]}
            ),
        }
        self.page.route(
            "**/api/chat",
            lambda r: r.fulfill(
                content_type="application/json", body=json.dumps(reply)
            ),
        )
        self.fill("Message", "First topic")
        self.click("Send to local model")
        self.page.get_by_text("A response", exact=True).wait_for()
        self.click("Conversation history")
        self.click("New conversation")
        self.assertEqual(self.page.locator("article.message").count(), 0)
        self.click("Conversation history")
        self.click("First topic")
        self.page.get_by_text("A response", exact=True).wait_for()

    def test_backup_restore(self):
        import json

        self.click("Settings")
        self.page.get_by_label("Workspace backup to restore").set_input_files(
            {
                "name": "backup.json",
                "mimeType": "application/json",
                "buffer": json.dumps(
                    {"notes": ["Restored idea"], "cards": []}
                ).encode(),
            }
        )
        self.click("Import as new projects")
        self.page.get_by_role("status").get_by_text("Imported 1 projects.").wait_for()
        self.click("Notebook")
        self.assertEqual(
            self.page.get_by_label("Note 1").input_value(), "Restored idea"
        )
        self.click("Conversation history")
        self.page.get_by_label("Project", exact=True).select_option("0")
        self.assertEqual(self.page.locator("article").count(), 0)

    def test_chat_document_pages_branch_and_project_recall(self):
        import json
        from docx import Document
        from office import MIMES, export_file

        requests = []

        def respond(route):
            requests.append(route.request.post_data_json)
            route.fulfill(
                content_type="application/json",
                body=json.dumps(
                    {
                        "model": "Fixture",
                        "response": json.dumps(
                            {
                                "blocks": [
                                    {
                                        "type": "paragraph",
                                        "text": "Retrieval practice strengthens recall.",
                                    }
                                ]
                            }
                        ),
                    }
                ),
            )

        self.page.route("**/api/chat", respond)
        self.click("Attach a document")
        self.page.get_by_label("Import TXT, PDF or Office file").set_input_files(
            {
                "name": "note.docx",
                "mimeType": MIMES["docx"],
                "buffer": export_file("docx", "Notes", "Retrieval from memory."),
            }
        )
        self.page.get_by_text("Office text imported.", exact=False).wait_for()
        self.fill("Message", "Explain retrieval")
        self.click("Send to local model")
        self.click("Save as editable page")
        self.assertIn(
            "Retrieval practice", self.page.get_by_label("Document text").input_value()
        )
        self.fill("Document title", "Study notes")
        self.page.get_by_text("Saved versions", exact=True).click()
        self.click("Save version")
        self.fill("Document text", "Edited draft")
        self.click("Restore version 1 · Study notes")
        self.page.reload()
        self.click("Artifacts")
        self.assertIn(
            "Retrieval practice", self.page.get_by_label("Document text").input_value()
        )
        with self.page.expect_download() as event:
            self.click("Download Office file")
        self.assertEqual(Document(event.value.path()).paragraphs[0].text, "Study notes")
        self.page.once("dialog", lambda dialog: dialog.accept())
        self.click("Delete this page")
        self.assertEqual(self.page.get_by_label("Document text").input_value(), "")
        self.click("Chat")
        self.click("Branch from this reply")
        self.click("Conversation history")
        self.fill("Search saved conversations", "unmatched")
        self.assertEqual(
            self.page.get_by_role(
                "button", name="Explain retrieval", exact=True
            ).count(),
            0,
        )
        self.fill("Search saved conversations", "strengthens")
        self.page.get_by_role("button", name="Explain retrieval", exact=True).wait_for()
        self.click("New conversation")
        self.click("Chat options")
        self.page.get_by_label("Previous project conversations").select_option(
            "Find relevant past messages"
        )
        self.click("Close chat settings")
        self.fill("Message", "What strengthens recall?")
        self.click("Send to local model")
        self.page.get_by_text("Sources used in this message").click()
        self.assertIn(
            "Earlier project conversation", requests[-1]["messages"][-1]["content"]
        )
        self.assertIn("Retrieval from memory.", requests[0]["messages"][-1]["content"])

    def test_chat_interactive_signed_table(self):
        import json

        blocks = [
            {
                "type": "table",
                "headers": ["Group", "Change"],
                "rows": [["B", "10"], ["A", "-2"]],
            }
        ]
        self.page.route(
            "**/api/chat",
            lambda r: r.fulfill(
                content_type="application/json",
                body=json.dumps(
                    {"model": "Fixture", "response": json.dumps({"blocks": blocks})}
                ),
            ),
        )
        self.fill("Message", "Show the table")
        self.click("Send to local model")
        self.click("Sort by Change")
        table = self.page.locator("article.assistant table")
        self.assertEqual(table.locator("tbody tr").first.inner_text(), "A\t-2")
        self.page.get_by_text("Chart this table").click()
        bars = self.page.locator(".chart-bar")
        self.assertEqual(bars.first.evaluate("el=>el.style.right"), "50%")
        self.click("Sort by Change")
        self.assertEqual(bars.first.evaluate("el=>el.style.left"), "50%")

    def test_transcript_conversation(self):
        import json

        requests = []

        def respond(route):
            requests.append(route.request.post_data_json["messages"])
            answer = (
                "Spacing means leaving time between reviews."
                if len(requests) == 1
                else "Review again tomorrow."
            )
            route.fulfill(
                content_type="application/json",
                body=json.dumps(
                    {
                        "model": "fixture",
                        "response": json.dumps(
                            {"blocks": [{"type": "paragraph", "text": answer}]}
                        ),
                    }
                ),
            )

        self.page.route("**/api/chat", respond)
        self.click("Voice")
        self.fill("Transcript or text to read", "What is spacing?")
        self.click("Ask using transcript")
        self.page.get_by_text(
            "Spacing means leaving time between reviews.", exact=True
        ).wait_for()
        self.fill("Transcript or text to read", "Give me an example.")
        self.click("Ask using transcript")
        self.page.get_by_text("Review again tomorrow.").wait_for()
        self.assertEqual(len(requests[1]), 3)
        self.click("Chat")
        self.page.get_by_text("Review again tomorrow.").wait_for()

    @unittest.skipIf(
        os.getenv("ALILM_BROWSER") == "webkit",
        "Headless WebKit canvas video fixture delivers no preview frames",
    )
    def test_camera_frame_is_stopped_and_used_for_vision(self):
        import json

        self.page.evaluate("""() => {
          const canvas=document.createElement('canvas');canvas.width=64;canvas.height=64;
          canvas.getContext('2d').fillRect(0,0,64,64);
          const stream=canvas.captureStream(5);window.cameraTestTrack=stream.getVideoTracks()[0];
          Object.defineProperty(navigator.mediaDevices,'getUserMedia',{value:async()=>{setTimeout(()=>canvas.getContext('2d').fillRect(0,0,64,64),80);return stream;}});
        }""")
        self.click("Images")
        self.click("Open camera")
        self.page.wait_for_function("document.querySelector('video').videoWidth>0")
        self.click("Use camera frame")
        self.page.locator('img[alt="Selected image"]').wait_for(state="visible")
        self.assertEqual(
            self.page.evaluate("window.cameraTestTrack.readyState"), "ended"
        )
        seen = []

        def vision(route):
            seen.append(route.request.post_data_json["image"])
            route.fulfill(
                content_type="application/json",
                body=json.dumps({"model": "Fixture", "text": "Captured frame."}),
            )

        self.page.route("**/api/vision", vision)
        self.fill("Question about the image", "What is shown?")
        self.click("Ask local vision model")
        self.page.get_by_text("Captured frame.").wait_for()
        self.assertTrue(seen[0].startswith("/9j/"))

    def test_research_brief_download_and_page(self):
        import json

        self.click("Source research")
        self.page.get_by_text("Research brief", exact=True).click()
        self.page.route("https://en.wikipedia.org/**", lambda route: route.abort())
        self.page.route(
            "https://api.crossref.org/works?*",
            lambda route: route.fulfill(
                content_type="application/json",
                headers={"Access-Control-Allow-Origin": "*"},
                body=json.dumps(
                    {
                        "message": {
                            "items": [
                                {
                                    "DOI": "10.1234/example",
                                    "title": ["Retrieval study"],
                                    "abstract": "Recall practice helps retrieval.",
                                }
                            ]
                        }
                    }
                ),
            ),
        )
        self.fill("Public research question", "What is retrieval?")
        self.click("Run source research")
        self.page.get_by_text("Unavailable providers: Wikipedia").wait_for()
        with self.page.expect_download() as event:
            self.click("Download research brief")
        report = event.value.path().read_text()
        for value in (
            "Recall practice helps retrieval.",
            "https://doi.org/10.1234/example",
            "Unavailable providers: Wikipedia",
        ):
            self.assertIn(value, report)
        self.click("Edit brief as project page")
        self.assertEqual(self.page.get_by_label("Document text").input_value(), report)

    def test_camera_permission_denial_preserves_image_upload(self):
        self.click("Images")
        self.page.evaluate(
            """() => Object.defineProperty(navigator.mediaDevices,'getUserMedia',{value:async()=>{throw new DOMException('Camera permission denied','NotAllowedError')}})"""
        )
        self.click("Open camera")
        self.page.get_by_role("status").get_by_text(
            "Camera permission denied"
        ).wait_for()
        self.assertTrue(self.page.get_by_label("Image on this device").is_enabled())

    def test_project_skill_controls_actual_model_request(self):
        import json

        self.click("Settings")
        self.page.get_by_text("Project skills", exact=True).click()
        self.fill("Skill name", "Recall coach")
        self.fill("Skill instructions", "Ask about retrieval before giving a hint.")
        self.click("Save skill")
        self.click("Chat")
        self.click("Chat options")
        self.page.get_by_label("Chat skill", exact=True).select_option("Recall coach")
        messages = []

        def respond(route):
            messages.extend(route.request.post_data_json["messages"])
            route.fulfill(
                content_type="application/json",
                body=json.dumps(
                    {
                        "model": "fixture",
                        "response": json.dumps(
                            {
                                "blocks": [
                                    {
                                        "type": "paragraph",
                                        "text": "What can you recall?",
                                    }
                                ]
                            }
                        ),
                    }
                ),
            )

        self.page.route("**/api/chat", respond)
        self.click("Close chat settings")
        self.fill("Message", "Help me study")
        self.click("Send to local model")
        self.page.get_by_text("What can you recall?").wait_for()
        self.assertIn(
            "Ask about retrieval before giving a hint.", messages[-1]["content"]
        )
        self.page.reload()
        self.assertEqual(
            self.page.get_by_label("Chat skill", exact=True).input_value(),
            "Recall coach",
        )

    def test_editable_flow_diagram_png(self):
        from PIL import Image

        self.click("Images")
        self.page.get_by_text("Study flow diagram").click()
        self.fill("Diagram title", "Recall process")
        self.fill(
            "Diagram stages (one per line)",
            "Encode material\nRetrieve from memory\nCheck against notes",
        )
        self.click("Preview diagram")
        self.page.get_by_role(
            "img",
            name="Recall process. Encode material. Retrieve from memory. Check against notes",
        ).wait_for()
        with self.page.expect_download() as item:
            self.click("Download diagram PNG")
        with Image.open(item.value.path()) as png:
            self.assertEqual(png.format, "PNG")
            self.assertEqual(png.width, 920)
            self.assertGreater(len(png.getcolors(2000000)), 50)

    def test_keyed_practice_quiz(self):
        self.click("Past papers")
        self.fill("Paper code and session", "Quiz fixture")
        self.fill("Year", "2026")
        self.fill(
            "Question paper text",
            "01 Which is recall?\nA) Retrieving material\nB) Recording sound",
        )
        self.fill("Corresponding mark scheme text", "01 Correct option: A")
        self.click("Index paper")
        self.click("Quiz matching multiple-choice questions")
        self.click("Choose B")
        self.page.get_by_text("You chose B. The matched key gives A.").wait_for()
        self.click("Finish quiz")
        self.page.get_by_text("0 of 1 correct").wait_for()
        self.page.reload()
        self.click("Past papers")
        self.page.get_by_label("Attempt status").select_option("Answered")
        self.page.get_by_text("1 matching question", exact=True).wait_for()
