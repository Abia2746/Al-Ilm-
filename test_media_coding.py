import io
import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from PIL import Image, ImageDraw, ImageFont
from coding import git, propose
from media import ocr, visual_chat


def sample():
    img = Image.new("RGB", (600, 100), "white")
    ImageDraw.Draw(img).text(
        (15, 15),
        "Memory and recall",
        fill="black",
        font=ImageFont.truetype("DejaVuSans.ttf", 40),
    )
    f = io.BytesIO()
    img.save(f, "PNG")
    return f.getvalue()


class MediaCoding(unittest.TestCase):
    def test_real_ocr(self):
        self.assertIn("Memory and recall", ocr(sample()))

    def test_vision_image_in_last_message(self):
        def infer(path, body):
            if path == "show":
                return {"capabilities": ["vision"]}
            self.assertTrue(body["messages"][-1]["images"][0])
            return {"message": {"content": "fixture"}}

        self.assertEqual(
            visual_chat(
                sample(),
                [{"role": "user", "content": "Describe"}],
                [(1, "local")],
                infer,
            )["text"],
            "fixture",
        )

    def test_remote_vision_refused(self):
        with self.assertRaises(ValueError):
            visual_chat(
                sample(),
                [],
                [(1, "local")],
                lambda *args: {
                    "capabilities": ["vision"],
                    "remote_host": "remote.example",
                },
            )

    def test_patch_and_scope(self):
        with tempfile.TemporaryDirectory() as d:
            git(d, "init", "-q")
            git(d, "remote", "add", "origin", "https://github.com/Abia2746/Al-Ilm-.git")
            f = Path(d) / "README.md"
            f.write_text("before\n")
            git(d, "add", "README.md")
            with (
                patch("coding.models", return_value=[(10, "local")]),
                patch(
                    "coding.ollama",
                    side_effect=[
                        {},
                        {
                            "message": {
                                "content": json.dumps({"replacement": "after\n"})
                            }
                        },
                    ],
                ),
            ):
                result = propose(d, "README.md", "update")
            self.assertIn("+after", result)
            self.assertEqual(f.read_text(), "before\n")
            git(d, "remote", "set-url", "origin", "https://example.org/unrelated")
            with self.assertRaises(ValueError):
                propose(d, "README.md", "update")

    def test_invalid_python_repaired_then_checked(self):
        with tempfile.TemporaryDirectory() as root:
            git(root, "init", "-q")
            git(
                root,
                "remote",
                "add",
                "origin",
                "https://github.com/Abia2746/Al-Ilm-.git",
            )
            (Path(root) / "lesson.py").write_text("value=1\n")
            git(root, "add", "lesson.py")
            responses = [
                {},
                {"message": {"content": json.dumps({"replacement": "value=) "})}},
                {"message": {"content": json.dumps({"replacement": "value=2"})}},
            ]
            with (
                patch("coding.models", return_value=[(1, "local")]),
                patch("coding.ollama", side_effect=responses) as adapter,
            ):
                patch_text = propose(root, "lesson.py", "Set value to two")
            self.assertIn("+value=2", patch_text)
            self.assertIn(
                "Diagnostic:", adapter.call_args.args[1]["messages"][-1]["content"]
            )
            self.assertEqual((Path(root) / "lesson.py").read_text(), "value=1\n")


class PublishPatch(unittest.TestCase):
    def test_draft_pr_workflow(self):
        from publish_patch import publish

        with tempfile.TemporaryDirectory() as d:
            git(d, "init", "-q")
            git(d, "remote", "add", "origin", "https://github.com/Abia2746/Al-Ilm-.git")
            (Path(d) / "app.mjs").write_text("export const x=1;\n")
            git(d, "add", "app.mjs")
            git(
                d,
                "-c",
                "user.name=Test",
                "-c",
                "user.email=test@example.invalid",
                "commit",
                "-qm",
                "initial",
            )
            head = git(d, "rev-parse", "HEAD").strip()
            calls = []

            def api(route, payload=None):
                calls.append((route, payload))
                if route == "git/ref/heads/main":
                    return {"object": {"sha": head}}
                if route in ("git/trees", "git/commits"):
                    return {"sha": "object"}
                if route == "pulls":
                    return {"html_url": "fixture"}
                return {}

            patch = "--- a/app.mjs\n+++ b/app.mjs\n@@ -1 +1 @@\n-export const x=1;\n+export const x=2;\n"
            self.assertEqual(publish(d, "app.mjs", patch, api), "fixture")
            self.assertTrue(calls[-1][1]["draft"])
            calls.clear()
            with self.assertRaises(subprocess.CalledProcessError):
                publish(d, "app.mjs", patch.replace("x=2", "x=("), api)
            self.assertEqual(len(calls), 1)


class CodeTestWorkspace(unittest.TestCase):
    def test_isolated_snapshot_excludes_untracked_files(self):
        from code_tests import prepared_tree

        with (
            tempfile.TemporaryDirectory() as root,
            tempfile.TemporaryDirectory() as dest,
        ):
            git(root, "init", "-q")
            git(root, "remote", "add", "origin", "git@github.com:Abia2746/Al-Ilm-.git")
            (Path(root) / "chat.mjs").write_text("export const x=1;\n")
            (Path(root) / ".env").write_text("private")
            git(root, "add", "chat.mjs")
            git(
                root,
                "-c",
                "user.name=Test",
                "-c",
                "user.email=test@example.invalid",
                "commit",
                "-qm",
                "base",
            )
            patch = "--- a/chat.mjs\n+++ b/chat.mjs\n@@ -1 +1 @@\n-export const x=1;\n+export const x=2;\n"
            prepared_tree(root, patch, Path(dest))
            self.assertFalse((Path(dest) / ".env").exists())
            self.assertIn("x=2", (Path(dest) / "chat.mjs").read_text())


class MultiFilePatch(unittest.TestCase):
    def test_one_commit_for_both_files_and_scope_enforcement(self):
        from publish_patch import publish
        from coding import selected_paths

        with tempfile.TemporaryDirectory() as d:
            git(d, "init", "-q")
            git(d, "remote", "add", "origin", "git@github.com:Abia2746/Al-Ilm-.git")
            files = ["a.mjs", "b.mjs"]
            for f in files:
                (Path(d) / f).write_text('export const label="blue";\n')
            git(d, "add", ".")
            git(
                d,
                "-c",
                "user.name=Test",
                "-c",
                "user.email=test@example.invalid",
                "commit",
                "-qm",
                "Initial",
            )
            values = {f: 'export const label="green";\n' for f in files}
            with (
                patch("coding.models", return_value=[(1, "local")]),
                patch(
                    "coding.ollama",
                    side_effect=[{}, {"message": {"content": json.dumps(values)}}],
                ),
            ):
                change = propose(d, files, "Change both labels.")
            calls = []

            def api(route, payload=None):
                calls.append((route, payload))
                if route == "git/ref/heads/main":
                    return {"object": {"sha": git(d, "rev-parse", "HEAD").strip()}}
                return {"sha": "test", "html_url": "test-pr"}

            self.assertEqual(publish(d, files, change, api), "test-pr")
            self.assertEqual(
                [r for r, p in calls],
                ["git/ref/heads/main", "git/trees", "git/commits", "git/refs", "pulls"],
            )
            self.assertEqual(
                {e["path"]: e["content"] for e in calls[1][1]["tree"]}, values
            )
            self.assertEqual(len(calls[2][1]["parents"]), 1)
            for bad in [
                ["a.mjs", "a.mjs"],
                ["../secret.md"],
                [".github/workflows/x.js"],
            ]:
                with self.assertRaises(ValueError):
                    selected_paths(bad)
            calls.clear()
            with self.assertRaises((ValueError, subprocess.CalledProcessError)):
                publish(d, ["a.mjs"], change, api)
            self.assertEqual([r for r, p in calls], ["git/ref/heads/main"])
