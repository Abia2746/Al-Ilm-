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

    def test_exact_percentage_and_division_in_chat(self):
        examples = {
            "What is 17.5% of 80?": "14",
            "Calculate 0.1 percent of .25": "0.00025",
            "Calculate percentage change from 24 to 18": "-25%",
            "Percentage change from 3 to 4": "100/3%",
            "percentage change from 0 to 3": "Percentage change from zero is undefined.",
            "-1 ÷ 8": "-0.125",
            "100 divided by 15": "20/3",
            "1 / 0": "Division by zero is undefined.",
        }
        import json

        for question, expected in examples.items():
            with self.subTest(question=question):
                result = generate(
                    {
                        "messages": [{"role": "user", "content": question}],
                        "mode": "Auto",
                    }
                )
                self.assertEqual(result["model"], "Exact arithmetic")
                self.assertEqual(
                    json.loads(result["response"])["blocks"][0]["text"], expected
                )
        self.assertIsNone(exact_math("Explain when to use 10% of 20."))
        self.assertIsNone(exact_math("percentage change from -3 to 4"))

    def test_auto_modes(self):
        self.assertEqual(auto_mode([{"content": "Evaluate the claim"}]), "High")
        self.assertEqual(auto_mode([{"content": "Explain this"}]), "Medium")
        self.assertEqual(auto_mode([{"content": "Hello"}]), "Instant")

    def test_measured_routing_selects_higher_score_then_latency_and_declines_stale_files(
        self,
    ):
        from local_model import measured_model
        from pathlib import Path
        from tempfile import TemporaryDirectory

        with TemporaryDirectory() as directory:
            files = [Path(directory) / name for name in ["small", "big"]]
            report = {
                "benchmark": "reasoning-six-v1",
                "context_tokens": 2048,
                "files": {},
            }
            for i, file in enumerate(files):
                file.write_bytes(b"a" * (i + 1))
                report["files"][str(file.resolve())] = {
                    "size": file.stat().st_size,
                    "mtime_ns": file.stat().st_mtime_ns,
                    "modes": {
                        "High": {"n": 6, "exact": 5 - i, "median_seconds": 4 - i}
                    },
                }
            self.assertEqual(measured_model(files, "High", report), files[0])
            report["files"][str(files[1].resolve())]["modes"]["High"]["exact"] = 5
            self.assertEqual(measured_model(files, "High", report), files[1])
            files[0].write_bytes(b"replacement")
            self.assertIsNone(measured_model(files, "High", report))

    def test_stream_fallback_only_before_visible_output(self):
        from unittest.mock import patch
        from local_model import stream_chat

        def fail(file, messages, mode):
            if file == "large":
                raise ValueError("model exited")
            yield {"final": {"model": "small"}}

        def partial(file, messages, mode):
            yield {"delta": "Started"}
            raise ValueError("model exited")

        with (
            patch("local_model.model_path", return_value="large"),
            patch("local_model.chat_candidates", return_value=["large", "small"]),
        ):
            with patch("local_model._stream_file", side_effect=fail):
                self.assertEqual(
                    list(stream_chat([], "High")), [{"final": {"model": "small"}}]
                )
            with patch("local_model._stream_file", side_effect=partial) as adapter:
                stream = stream_chat([], "High")
                self.assertEqual(next(stream), {"delta": "Started"})
                with self.assertRaises(ValueError):
                    next(stream)
                self.assertEqual(adapter.call_count, 1)
