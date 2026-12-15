import tempfile
import unittest
from importlib.util import find_spec
from pathlib import Path
from unittest.mock import patch

from studio import assets, domain, engine, gallery, server


class FixedSampleTests(unittest.TestCase):
    def test_digest_and_original_are_pinned(self):
        self.assertEqual(engine.sha(gallery.FILE), gallery.DIGEST)
        with tempfile.TemporaryDirectory() as tmp:
            file = Path(tmp) / "sample.wav"
            file.write_bytes(b"changed")
            with patch.object(gallery, "FILE", file):
                with self.assertRaises(ValueError):
                    gallery.draft()
                self.assertEqual(server.engineer_sample().status_code, 409)

    def test_cues_fall_back_when_invalid(self):
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.object(server, "ROOT", Path(tmp)),
            patch.object(engine, "MEDIA", Path(tmp)),
        ):
            key = engine.uid()
            for ext in [".wav", ".json"]:
                engine.path(key, ext).touch()
            for cues in (
                [[0, "从头"], [12.5, "听衔接"]],
                [[1, "不从零开始"]],
                [[0, "开头"], [0, "重复"]],
                [[0, "开头"], [None, "缺失"]],
            ):
                take = dict(id=key, name="定版", note="试听")
                engine.save(
                    Path(tmp) / "comparison.json",
                    dict(title="测试", takes=[take, take], cues=cues),
                )
                self.assertEqual(
                    server.comparison().get("cues"),
                    cues if cues[-1][0] == 12.5 else None,
                )

    @unittest.skipUnless(
        find_spec("soundfile") and find_spec("numpy"), "audio libraries"
    )
    def test_roundtrip_edited_sample_without_model_trace(self):
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.object(assets, "ROOT", Path(tmp)),
            patch.object(engine, "MEDIA", Path(tmp) / "media"),
        ):
            p = gallery.draft()
            src = domain.reference(p)
            self.assertTrue(gallery.matches(src))
            self.assertNotIn("trace", src)
            self.assertFalse(gallery.matches(src | dict(sha256="0" * 64)))
            item = domain.clone_item(p, "换一张照片试一试。")
            self.assertEqual(item["seed"], 97)
            archive = assets.package(p, "identity")
            back = assets.unpack((Path(tmp) / (archive + ".zip")).read_bytes())
            self.assertEqual(
                engine.verify(domain.reference(back)).read_bytes(), gallery.sample()
            )
            self.assertFalse(back.get("confirmed") or back.get("identity"))
            self.assertEqual(back["transcript"], gallery.TRANSCRIPT)
