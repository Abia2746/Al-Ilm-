import io
import subprocess
import unittest
from unittest.mock import patch
from PIL import Image
from media import inspect_image

class ImageInspectionTests(unittest.TestCase):
    def sample(self):
        buffer = io.BytesIO()
        Image.new("RGB", (100, 50), (255, 255, 255)).save(buffer, "PNG")
        return buffer.getvalue()

    @patch("media.subprocess.run")
    def test_ocr_and_measured_properties(self, run):
        run.return_value.stdout = ("level\tpage_num\tblock_num\tpar_num\tline_num\tword_num\tleft\ttop\twidth\theight\tconf\ttext\n"
                                   "5\t1\t1\t1\t1\t1\t10\t5\t40\t10\t95\tExample\n").encode()
        result = inspect_image(self.sample())
        self.assertEqual((result["width"], result["height"]), (100, 50))
        self.assertEqual(result["brightness"], 255)
        self.assertEqual(result["text"], "Example")
        self.assertEqual(result["words"][0]["box"], [0.1, 0.1, 0.4, 0.2])
        self.assertEqual(result["words"][0]["confidence"], 95)

    @patch("media.subprocess.run", side_effect=subprocess.TimeoutExpired("tesseract", 25))
    def test_ocr_timeout_returns_only_measured_properties(self, run):
        result = inspect_image(self.sample())
        self.assertEqual(result["text"], "")
        self.assertEqual(result["words"], [])
        self.assertIn("OCR unavailable", result["ocrStatus"])

if __name__ == "__main__":
    unittest.main()
