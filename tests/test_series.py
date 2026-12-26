"""CPU checks. Real voice measurements are recorded separately in the case study."""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import numpy as np
import soundfile as sf

from studio import engine, series, series_mix, series_prepare, series_qa, series_report
from studio.runtime import load, sha
from studio.series_qa import RATE


class NarratorTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        for name in ("cache", "plans", "media"):
            (self.root / name).mkdir()
        self.ref = self.root / "voice.wav"
        sf.write(self.ref, np.full(RATE, 0.1), RATE)
        self.settings = series.profile(self.ref, "参考", "icl", 42)
        series.lock(self.root / "profile.json", self.settings)

    def test_published_series_recipe(self):
        """Check the production settings and timing without using private audio."""
        case = (
            Path(__file__).resolve().parents[1] / "voice-gallery/male-engineers/series"
        )
        record = load(case / "measurements.json")
        config = record["configuration"]
        for key in ("model", "revision", "seed"):
            self.assertEqual(self.settings[key], config[key])
        self.assertEqual(self.settings["mode"], config["mode"].lower())
        self.assertEqual(self.settings["params"], config["parameters"])
        review = record["listening_review"]
        expected = {item["episode"] for item in record["episodes"]}
        self.assertEqual(set(review["video_48k_sha256"]), expected)
        self.assertIn(review["comparison_episode"], expected)
        for item in record["episodes"]:
            with self.subTest(episode=item["episode"]):
                lines = series.script(case / (item["episode"] + ".txt"))
                parts = item["parts"]
                self.assertEqual(
                    [len(series_qa.normalize_text(line)) for line in lines],
                    [p["chars"] for p in parts],
                )
                self.assertEqual(item["seconds"] * RATE, series_mix.TARGET)
                frames = round(sum(p["end_s"] - p["start_s"] for p in parts) * RATE)
                self.assertAlmostEqual(
                    series_mix.timing(frames, len(parts)), 1, places=5
                )

    def test_mode_and_series_lock(self):
        for transcript, mode in [("", "icl"), ("参考", "x"), ("参考", "other")]:
            with self.assertRaises(ValueError):
                series.profile(self.ref, transcript, mode, 42)
        self.assertIsNone(series.profile(self.ref, "", "x", 42)["transcript"])
        path = self.root / "profile.json"
        for change in [
            dict(seed=97),
            dict(reference="changed"),
            dict(transcript="changed"),
            dict(revision="changed"),
            dict(params={}),
        ]:
            with self.assertRaises(ValueError):
                series.lock(path, self.settings | change)
        self.assertEqual(load(path), self.settings)

    def test_local_cuts_and_wrong_rate(self):
        out = self.root / "cuts"
        with self.assertRaises(ValueError):
            series_prepare.prepare(self.ref, None, (0, 0.5), (0.4, 1), out)
        self.assertFalse(out.exists())
        series_prepare.prepare(self.ref, None, (0.1, 0.5), (0.6, 1), out)
        self.assertEqual(len(series_qa.read_audio(out / "anchor.wav")), 9600)
        sf.write(self.ref, np.ones(1200), 16000)
        with self.assertRaises(ValueError):
            series_qa.read_audio(self.ref)

    def fake(self, item, work=None):
        key = engine.uid()
        path = (work or self.root) / "media" / (key + ".wav")
        sf.write(path, np.full(RATE, 0.15), RATE)
        return dict(
            **item,
            id=key,
            host=dict(
                ref_sha=self.settings["reference"],
                ref_text_sha=self.settings["transcript"],
                icl=True,
                revision=self.settings["revision"],
            ),
            rate=RATE,
            sha256=sha(path),
            samples=RATE,
            trace=dict(eos=True),
        )

    def test_resume_replace_and_integrity(self):
        source = self.root / "test.txt"
        source.write_text("第一句。\n第二句。", "utf8")
        synth = Mock(side_effect=self.fake)

        def run():
            series.render_scripts(self.root, self.settings, [source], synth)

        run()
        run()
        self.assertEqual(synth.call_count, 2)
        old = next((self.root / "plans").glob("*.json"))
        source.write_text("第一句。\n新结尾。", "utf8")
        run()
        self.assertEqual(synth.call_count, 3)
        self.assertEqual(len(list((self.root / "plans").glob("*.json"))), 2)
        _, take = next(series_mix.read_plan(self.root, old))
        (self.root / "media" / (take["id"] + ".wav")).write_bytes(b"changed")
        with self.assertRaises(ValueError):
            run()
        self.assertEqual(synth.call_count, 3)

    def test_truncation_is_not_cached(self):
        source = self.root / "test.txt"
        source.write_text("残句。", "utf8")
        with self.assertRaises(ValueError):
            series.render_scripts(
                self.root,
                self.settings,
                [source],
                lambda item: self.fake(item) | dict(trace=dict(eos=False)),
            )
        self.assertFalse(list((self.root / "cache").glob("*.json")))
        self.assertFalse(list((self.root / "plans").glob("*.json")))

    def test_cached_run_does_not_load_model(self):
        source = self.root / "test.txt"
        source.write_text("缓存中的完整一句。", "utf8")
        transcript = self.root / "ref.txt"
        transcript.write_text("参考", "utf8")
        plans = series.render_scripts(self.root, self.settings, [source], self.fake)
        with (
            patch.object(series, "check_base") as verify,
            patch.object(series, "session") as gpu,
        ):
            self.assertEqual(
                series.generate(self.root, self.ref, transcript, "icl", 42, [source]),
                plans,
            )
            gpu.assert_not_called()
            verify.assert_not_called()

    def test_no_transcript_in_speaker_only_mode(self):
        source = self.root / "only.txt"
        source.write_text("新一段。", "utf8")
        work = self.root / "isolated"
        with patch.object(series, "check_base"), patch.object(series, "session") as gpu:

            def synth(item):
                take = self.fake(item, work)
                take["host"].update(icl=False, ref_text_sha=None)
                return take

            gpu.return_value.__enter__.return_value = synth
            plans = series.generate(work, self.ref, None, "x", 42, [source])
            self.assertEqual(len(plans), 1)
            self.assertEqual(gpu.call_args.args[-1], "")

    def test_fit_without_stretch(self):
        clips = [np.ones(round(12.5 * RATE), np.float32)] * 7
        result, gaps, ratio = series_mix.fit(clips)
        self.assertEqual(ratio, 1)
        self.assertEqual(
            sum(map(len, result)) + sum(gaps) + series_mix.HEAD + series_mix.TAIL,
            90 * RATE,
        )
        self.assertEqual(gaps[-1] - gaps[-2], round(0.1 * RATE))
        for sec in (80.18, 102):
            with self.assertRaises(ValueError):
                series_mix.timing(round(sec * RATE), 6)
        for sec in (86.33, 87.68, 88.23):
            self.assertAlmostEqual(series_mix.timing(round(sec * RATE), 7), 1, places=5)

    def test_readback(self):
        self.assertEqual(series_qa.compare("两张卡，16 G。", "两张卡16g")["edits"], 0)
        self.assertEqual(
            series_qa.compare("有多快。", "有多")["differences"], [["快", ""]]
        )
        self.assertEqual(series_qa.compare("它", "他")["edits"], 1)

    def test_overlap_and_shared_material(self):
        a, b = np.eye(2)
        v = np.tile(a, (17, 1))
        v[3] = b
        stats = series_report.similarities(v, a, a)
        self.assertEqual(stats["adjacent"]["mean"], 1)
        self.assertEqual(stats["all_windows_min"], 0)
        self.assertEqual(stats["weakest_start_s"], 15)
        x = ({"episode": "a"}, v[::2], {"开头"})
        with self.assertRaises(ValueError):
            series_report.cross_episode(x, x)
        y = ({"episode": "b"}, np.tile(b, (9, 1)), {"其他"})
        self.assertEqual(series_report.cross_episode(x, y)["centroid"], 0)
        with self.assertRaises(ValueError):
            series_qa.unit([0, 0])


if __name__ == "__main__":
    unittest.main()
