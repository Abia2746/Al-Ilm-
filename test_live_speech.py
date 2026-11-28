import os
import re
import subprocess
import unittest
from media import transcribe


@unittest.skipUnless(
    os.getenv("ALILM_WHISPER_MODEL"), "Supply installed local Whisper weights."
)
class LiveSpeech(unittest.TestCase):
    def test_synthetic_voice_note(self):
        expected = "the quick brown fox jumps over the lazy dog"
        audio = subprocess.run(
            [
                "ffmpeg",
                "-v",
                "error",
                "-f",
                "lavfi",
                "-i",
                "flite=voice=slt:text=" + expected,
                "-c:a",
                "libopus",
                "-f",
                "webm",
                "pipe:1",
            ],
            capture_output=True,
            check=True,
        ).stdout
        text = transcribe(audio, "audio/webm", os.environ["ALILM_WHISPER_MODEL"])
        print("Transcription:", text)
        self.assertEqual(re.findall(r"[a-z]+", text.lower()), expected.split())
