import unittest
from source_change import prepare_source_change
class SourceChangeTests(unittest.TestCase):
    def test_unified_diff_and_syntax(self):
        result=prepare_source_change({"path":"src/app.py","original":"print(1)\n","revised":"print(2)\n"})
        self.assertIn("--- a/src/app.py\n+++ b/src/app.py\n",result["patch"])
        self.assertIn("-print(1)\n+print(2)\n",result["patch"])
        self.assertIn("syntax parsed",result["check"])
    def test_invalid_python(self):
        with self.assertRaisesRegex(ValueError,"syntax error"):
            prepare_source_change({"path":"app.py","original":"pass\n","revised":"if:\n"})
    def test_traversal_and_unchanged_refused(self):
        for path in ("../app.py","/app.py","a//app.py"):
            with self.assertRaises(ValueError):
                prepare_source_change({"path":path,"original":"a\n","revised":"b\n"})
        with self.assertRaisesRegex(ValueError,"No changes"):
            prepare_source_change({"path":"app.js","original":"a\n","revised":"a\n"})
    def test_no_final_newline_refused(self):
        with self.assertRaisesRegex(ValueError,"newline"):
            prepare_source_change({"path":"app.js","original":"a","revised":"b\n"})
if __name__=="__main__":
    unittest.main()
