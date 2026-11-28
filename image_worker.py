"""Separate process for local diffusion so model memory is released after each job."""

import json
import os
import sys
from media import generate_image

if __name__ == "__main__":
    params = json.load(sys.stdin)
    data = generate_image(
        params["prompt"],
        os.environ["ALILM_DIFFUSION_DIR"],
        params.get("quality", "Preview"),
    )
    json.dump({"image": data}, sys.stdout)
