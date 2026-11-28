import io
import os
import unittest
from PIL import Image, ImageDraw
from media import local_vision


@unittest.skipUnless(
    os.getenv("ALILM_VISION_DIR"), "Supply an installed local vision model."
)
class LiveVision(unittest.TestCase):
    def test_image_and_followup(self):
        image = Image.new("RGB", (384, 384), "white")
        ImageDraw.Draw(image).ellipse((45, 45, 339, 339), fill="red")
        binary = io.BytesIO()
        image.save(binary, "PNG")
        messages = [
            {
                "role": "user",
                "content": "What colour is the large shape? Answer in one word.",
            }
        ]
        first = local_vision(
            binary.getvalue(), messages, os.environ["ALILM_VISION_DIR"]
        )
        print("Colour:", first["text"])
        self.assertIn("red", first["text"].lower())
        messages.extend(
            [
                {"role": "assistant", "content": first["text"]},
                {"role": "user", "content": "What shape is it? Answer in one word."},
            ]
        )
        follow = local_vision(
            binary.getvalue(), messages, os.environ["ALILM_VISION_DIR"]
        )
        print("Shape:", follow["text"])
        self.assertRegex(follow["text"].lower(), r"circle|round|circular")
