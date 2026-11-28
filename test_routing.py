import unittest
from routing import exact_math, auto_mode
from server import generate


class Routing(unittest.TestCase):
    def test_decimal_comparisons_and_equal_values(self):
        self.assertEqual(
            exact_math("Which is larger, 0.9 or 0.11? Give only the larger number."),
            "0.9",
        )
        self.assertEqual(exact_math("Which is smaller -0.12 or -0.2?"), "-0.2")
        self.assertEqual(
            exact_math("Which is greater 0.10 or .1?"), "The numbers are equal."
        )

    def test_arithmetic_and_abstention(self):
        self.assertEqual(exact_math("Calculate 0.1 plus 0.2"), "0.3")
        self.assertEqual(exact_math("17 times -4"), "-68")
        self.assertIsNone(exact_math("Explain why 1 plus 2 equals 3"))
        self.assertEqual(
            generate(
                {"messages": [{"role": "user", "content": "2+2"}], "mode": "Auto"}
            )["model"],
            "Exact arithmetic",
        )

    def test_auto_modes(self):
        self.assertEqual(auto_mode([{"content": "Evaluate the claim"}]), "High")
        self.assertEqual(auto_mode([{"content": "Explain this"}]), "Medium")
        self.assertEqual(auto_mode([{"content": "Hello"}]), "Instant")
