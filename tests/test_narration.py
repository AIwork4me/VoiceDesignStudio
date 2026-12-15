import io
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np
import soundfile as sf

from studio import domain, engine, gallery, server
from studio.narration import paragraphs


class NarrationTests(unittest.TestCase):
    def test_splits(self):
        self.assertEqual(paragraphs("  听。  \n\r\n 想。"), ["听。", "想。"])
        self.assertEqual(paragraphs("显卡 1.25 倍！"), ["显卡 1.25 倍！"])
        text = "用 GPU 做一件事，先看这张照片。" * 30
        parts = paragraphs(text)
        self.assertGreater(len(parts), 1)
        self.assertEqual("".join(parts), text)
        self.assertTrue(all(x.endswith("。") for x in parts))
        self.assertEqual(paragraphs("无" * 250), ["无" * 250])

    def test_original_opening_and_sample(self):
        wav = gallery.narration_sample()
        long, rate = sf.read(wav, dtype="float32")
        ref, ref_rate = sf.read(gallery.FILE, dtype="float32")
        self.assertEqual(rate, ref_rate)
        self.assertEqual(len(long) / rate, 89.86)
        np.testing.assert_array_equal(long[: len(ref)], ref)
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.object(gallery, "LONG", Path(tmp)),
        ):
            (Path(tmp) / "sample.wav").write_bytes(b"edited")
            self.assertEqual(server.narration_sample().status_code, 409)

    def test_session_settings_pauses_and_export(self):
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.object(engine, "MEDIA", Path(tmp) / "media"),
        ):
            project = gallery.narration_draft()
            text = project["tests"][0]
            body = domain.clone_item(project, text)
            self.assertTrue(body["segment"])
            self.assertFalse(
                domain.clone_item(project, text, continuous=True)["segment"]
            )
            self.assertFalse(domain.clone_item(project, "第一句。")["segment"])
            self.assertEqual([len(x) for x in paragraphs(text)], [85, 147, 142])
            calls = []

            def generate(item):
                calls.append(item)
                return (
                    engine.record(
                        np.full(2400, 0.01 * len(calls), dtype="float32"), 24000
                    )
                    | item
                    | dict(elapsed=1.25)
                )

            m = SimpleNamespace(generate=generate, host={"ref_sha": gallery.DIGEST})
            engine.generate_items(
                m,
                Path(tmp),
                dict(items=[body], title="讲解"),
                lambda msg: None,
                lambda: None,
            )
            result = engine.load(Path(tmp) / "0.json")
            self.assertEqual(result["display_text"], text)
            self.assertEqual([call["seed"] for call in calls], [97] * 3)
            self.assertTrue(all(call["params"] == body["params"] for call in calls))
            self.assertEqual([call["display_text"] for call in calls], paragraphs(text))
            self.assertEqual(
                [part["start_sample"] for part in result["parts"]], [0, 10560, 25200]
            )
            combined, _ = sf.read(engine.verify(result))
            self.assertTrue(np.all(combined[2400:10560] == 0))
            for part in result["parts"]:
                start = part["start_sample"]
                np.testing.assert_array_equal(
                    combined[start : start + 2400], sf.read(engine.verify(part))[0]
                )
            audio = server.narration_export(result["id"])
            joined, rate = sf.read(io.BytesIO(audio.body))
            self.assertEqual(rate, 24000)
            np.testing.assert_array_equal(joined[:347520], sf.read(gallery.FILE)[0])
            np.testing.assert_array_equal(joined[359040:], combined)
            with self.assertRaises(ValueError):
                gallery.with_opening(result | dict(host={}))
            engine.path(result["id"]).write_bytes(b"changed")
            self.assertEqual(server.narration_export(result["id"]).status_code, 409)
