import base64
import unittest
from repository_reader import read_repository
SHA = "a" * 40
TREE = "b" * 40

class RepositoryReaderTests(unittest.TestCase):
    def test_inspect_pins_commit_and_excludes_symlinks(self):
        calls = []
        def get(path):
            calls.append(path)
            if len(calls) == 1:
                return {"private":False,"default_branch":"main","description":"Example"}
            if len(calls) == 2:
                return {"sha":SHA,"commit":{"tree":{"sha":TREE}}}
            return {"tree":[{"type":"blob","mode":"100644","path":"src/index.js","size":10},
                            {"type":"blob","mode":"120000","path":"link","size":5},
                            {"type":"blob","mode":"100644","path":".env","size":5}]}
        result=read_repository({"repo":"example/demo","action":"inspect"},get)
        self.assertEqual(result["commit"],SHA)
        self.assertEqual(result["files"],[{"path":"src/index.js","size":10}])
        self.assertTrue(calls[-1].endswith(TREE+"?recursive=1"))

    def test_file_read_uses_immutable_commit(self):
        def get(path):
            self.assertTrue(path.endswith("?ref="+SHA))
            return {"type":"file","encoding":"base64","size":5,"content":base64.b64encode(b"hello").decode()}
        result=read_repository({"repo":"example/demo","action":"file","commit":SHA,"path":"src/a.txt"},get)
        self.assertEqual(result["text"],"hello")

    def test_audit_larger_file_and_syntax_facts(self):
        content = ("# " + "x" * 150000 + "\nimport json\n\ndef main():\n    return 1\n").encode()
        def get(path):
            return {"type":"file","encoding":"base64","size":len(content),"content":base64.b64encode(content).decode()}
        args={"repo":"example/demo","commit":SHA,"path":"src/app.py"}
        with self.assertRaises(ValueError):
            read_repository({**args,"action":"file"},get)
        result=read_repository({**args,"action":"audit_file"},get)
        self.assertEqual(result["facts"]["declarations"],[{"name":"main","line":4}])
        self.assertEqual(result["facts"]["imports"],[{"name":"json","line":2}])
        self.assertIn("syntax parsed",result["facts"]["syntax"])

    def test_private_and_invalid_targets_refused(self):
        with self.assertRaisesRegex(ValueError,"public"):
            read_repository({"repo":"example/demo","action":"inspect"},lambda p:{"private":True})
        with self.assertRaises(ValueError):
            read_repository({"repo":"example/demo","action":"file","commit":SHA,"path":"../secret"},lambda p:self.fail("unexpected request"))
        with self.assertRaises(ValueError):
            read_repository({"repo":"https://evil.example/","action":"inspect"},lambda p:self.fail("unexpected request"))

if __name__ == "__main__":
    unittest.main()
