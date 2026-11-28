import base64
import io
import os
import unittest
from PIL import Image, ImageStat
from media import generate_image


@unittest.skipUnless(
    os.getenv("ALILM_DIFFUSION_DIR"),
    "Supply an installed diffusion model with safety checker.",
)
class LiveImage(unittest.TestCase):
    def test_local_generation(self):
        data = generate_image(
            "A green ceramic teapot on a white wooden kitchen table, daylight",
            os.environ["ALILM_DIFFUSION_DIR"],
        )
        with Image.open(io.BytesIO(base64.b64decode(data, validate=True))) as image:
            self.assertEqual(image.size, (256, 256))
            self.assertGreater(max(ImageStat.Stat(image).stddev), 5)
