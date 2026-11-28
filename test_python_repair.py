import unittest
from python_repair import repair_step

SOURCE = "# Keep this header.\n\ndef multiply(a, b):\n    return a + b\n\n# Keep this footer.\ndef untouched():\n    return 7\n"
CASES = [{"args":[2,3],"expected":6},{"args":[0,5],"expected":0},{"args":[-2,3],"expected":-6},{"args":[1,1],"expected":1}]
BASE = {"path":"fixture.py","source":SOURCE,"function":"multiply","cases":CASES}

class PythonRepairTests(unittest.TestCase):
    def test_baseline_and_correct_repair(self):
        report=repair_step({**BASE,"action":"inspect"})
        self.assertEqual(report["baseline"]["passed"],0)
        good="def multiply(a, b):\n    return a * b\n"
        result=repair_step({**BASE,"action":"evaluate","candidate":good})
        self.assertTrue(result["eligible"])
        self.assertEqual(result["candidate_tests"]["passed"],4)
        self.assertEqual(result["revised"],SOURCE.replace("def multiply(a, b):\n    return a + b\n",good))
    def test_failed_candidate_cannot_produce_patch(self):
        result=repair_step({**BASE,"action":"evaluate","candidate":"def multiply(a, b):\n    return 0\n"})
        self.assertFalse(result["eligible"])
        self.assertNotIn("revised",result)
        self.assertNotIn("patch",result)
    def test_reject_signature_and_extra_top_level_code(self):
        for candidate in ("def multiply(x, b):\n    return x * b\n","def multiply(a, b):\n    return a * b\n\nprint(1)\n","def multiply(a,b):\n    return open('data')\n"):
            with self.subTest(candidate=candidate), self.assertRaises(ValueError):
                repair_step({**BASE,"action":"evaluate","candidate":candidate})
    def test_already_passing_baseline_is_not_repaired(self):
        with self.assertRaises(ValueError):
            repair_step({**BASE,"source":SOURCE.replace("a + b","a * b"),"action":"inspect"})
    def test_ambiguous_function_is_not_repaired(self):
        with self.assertRaises(ValueError):
            repair_step({**BASE,"source":SOURCE+"\ndef multiply(a,b):\n    return 0\n","action":"inspect"})
    def test_decorated_function_is_not_repaired(self):
        with self.assertRaises(ValueError):
            repair_step({**BASE,"source":SOURCE.replace("def multiply","@decorator\ndef multiply"),"action":"inspect"})

if __name__=="__main__":
    unittest.main()
