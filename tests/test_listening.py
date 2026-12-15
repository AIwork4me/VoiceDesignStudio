"""CPU-only listening copy tests. No generated voices or user media needed."""

import io
import tempfile
import unittest
from importlib.util import find_spec
from pathlib import Path
from unittest.mock import patch

from studio import engine, listening, server


@unittest.skipUnless(
    all(find_spec(lib) for lib in ("numpy", "soundfile", "scipy")),
    "requires the Studio audio packages",
)
class ListeningTests(unittest.TestCase):
    def setUp(self):
        import numpy as np

        self.sr = 24000
        self.tone = (0.4 * np.sin(np.arange(7200) * 2 * np.pi * 220 / self.sr)).astype(
            "f4"
        )
        self.pause = np.zeros(12000, dtype="f4")

    def test_keep_speech_breaths_short_pauses_and_ends(self):
        import numpy as np

        breath = np.random.default_rng(0).normal(0, 0.01, 7200)
        keep = np.concatenate(
            [self.pause, self.tone, breath, self.pause[:4320], self.tone, self.pause]
        )
        np.testing.assert_array_equal(listening.tighten(keep, self.sr), keep)
        np.testing.assert_array_equal(
            listening.tighten(self.tone[:50], self.sr), self.tone[:50]
        )

    def test_only_remove_interior_silence(self):
        import numpy as np

        samples = np.concatenate([self.tone, self.pause, self.tone])
        out = listening.tighten(samples, self.sr)
        self.assertEqual(len(samples) - len(out), 24 * 240)
        np.testing.assert_array_equal(out[out != 0], samples[samples != 0])

    def test_loudness_copy_follows_original_timing(self):
        import numpy as np

        gap = np.full_like(self.pause, 0.002)
        original = np.concatenate([self.tone, gap, self.tone])
        matched = 2 * original
        paced = listening.tighten(original, self.sr)
        self.assertLess(len(paced), len(original))
        self.assertEqual(len(listening.tighten(matched, self.sr)), len(original))
        np.testing.assert_array_equal(
            listening.tighten(matched, self.sr, timing=original), 2 * paced
        )

    def test_room_level_direct_arrival_and_tail(self):
        import numpy as np

        x = np.zeros(24000, dtype="f4")
        x[1000] = 0.95
        y = listening.small_room(x, self.sr)
        self.assertEqual(len(y), len(x))
        self.assertTrue(np.isfinite(y).all())
        self.assertEqual(np.argmax(abs(y)), 1000)
        self.assertLessEqual(np.max(abs(y)), 0.98)
        self.assertAlmostEqual(float(np.std(y) / np.std(x)), 1, places=5)
        self.assertGreater(np.linalg.norm(y[1180:2100]), 0.07)
        self.assertLess(np.linalg.norm(y[4100:]), 1e-5)
        np.testing.assert_array_equal(y, listening.small_room(x, self.sr))

    def test_copy_is_separate_and_uses_verified_source(self):
        import numpy as np
        import soundfile as sf

        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.object(engine, "MEDIA", Path(tmp)),
        ):
            samples = np.concatenate([self.tone, self.pause, self.tone])
            r = engine.record(samples, self.sr)
            key = r["id"]
            path = engine.path(key)
            matched = engine.path(key, ".listen.wav")
            sf.write(matched, samples * 0.5, self.sr)
            r["listen"] = engine.inspect_audio(matched)
            engine.save(engine.path(key, ".json"), r)
            original = path.read_bytes()
            files = sorted(Path(tmp).iterdir())
            self.assertEqual(server.listening_copy(key).status_code, 400)
            self.assertEqual(
                server.listening_copy("../private", room=True).status_code, 404
            )
            for pace, room in [(True, False), (False, True), (True, True)]:
                response = server.listening_copy(key, pace=pace, room=room, listen=True)
                self.assertEqual(response.media_type, "audio/wav")
                y, rate = sf.read(io.BytesIO(response.body))
                self.assertEqual(rate, self.sr)
                self.assertEqual(len(y), len(samples) - (5760 if pace else 0))
                self.assertLess(np.max(abs(y)), 0.3)
            self.assertEqual(sorted(Path(tmp).iterdir()), files)
            self.assertEqual(path.read_bytes(), original)
            self.assertEqual(engine.verify(r), path)
            matched.write_bytes(b"changed")
            self.assertEqual(
                server.listening_copy(key, room=True, listen=True).status_code, 409
            )
            self.assertEqual(server.listening_copy(key, room=True).status_code, 200)
            path.write_bytes(b"changed")
            self.assertEqual(server.listening_copy(key, pace=True).status_code, 409)
