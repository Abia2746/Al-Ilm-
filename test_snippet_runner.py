import unittest
from snippet_runner import run_cases

class SnippetRunnerTests(unittest.TestCase):
    def run_example(self, source, cases):
        return run_cases({"source":source,"cases":cases})

    def test_actual_return_values_and_failure(self):
        r=self.run_example("def add(a,b):\n    return a+b", [
            {"args":[2,3],"expected":5},{"args":[2,3],"expected":6}])
        self.assertEqual(r["passed"],1)
        self.assertEqual(r["results"][1]["actual"],5)

    def test_bounded_loop_and_conditions(self):
        r=self.run_example("def total(xs):\n    n=0\n    for x in xs:\n        if x>0:\n            n=n+x\n    return n", [
            {"args":[[1,-2,3]],"expected":4}])
        self.assertEqual(r["passed"],1)

    def test_imports_attributes_and_unapproved_calls_rejected(self):
        for source in (
            "import os\ndef f():\n    return 1",
            "def f():\n    return (1).__class__",
            "def f():\n    return open('file')",
            "def f():\n    return f()",
            "def f():\n    while True:\n        pass",
            "def f():\n    if False:\n        import os\n    return 1",
        ):
            with self.subTest(source=source), self.assertRaises(ValueError):
                self.run_example(source,[{"args":[],"expected":1}])

    def test_large_range_and_step_budget(self):
        r=self.run_example("def f():\n    return len(range(101))",[{"args":[],"expected":101}])
        self.assertFalse(r["results"][0]["passed"])
        r=self.run_example("def f():\n    n=0\n    for i in range(100):\n        for j in range(100):\n            n=n+1\n    return n",[{"args":[],"expected":10000}])
        self.assertIn("step limit",r["results"][0]["error"])

    def test_runtime_error_retained(self):
        r=self.run_example("def f(x):\n    return 1/x",[{"args":[0],"expected":0}])
        self.assertFalse(r["results"][0]["passed"])
        self.assertIn("division by zero",r["results"][0]["error"])

if __name__=="__main__":
    unittest.main()
