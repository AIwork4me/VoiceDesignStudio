"""CPU-only report checks with temporary WAV files and a simulated voice meter."""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import numpy as np
import soundfile as sf

from studio import series_report as report
from studio.runtime import save, sha
from studio.series import fingerprint
from studio.series_qa import RATE


class ReportDurationTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.work = Path(temp.name)
        self.folder = self.work / "test"
        self.folder.mkdir()
        save(self.work / "profile.json", {})
        self.anchor, self.other = np.eye(2)

    def receipt(self, samples, video_delta=0):
        audio = self.folder / "narration.wav"
        video = self.folder / "video-48k.wav"
        pcm = np.full(samples, 0.1, np.float32)
        pcm[-1] = 0.5  # A marker to check that the last window reaches the end.
        sf.write(audio, pcm, RATE)
        sf.write(video, np.repeat(pcm, 2)[: 2 * samples + video_delta], 2 * RATE)
        mid = samples // 2
        return dict(
            plan="test.json",
            profile=fingerprint({}),
            rate=RATE,
            samples=samples,
            tempo=1.0,
            sha256=sha(audio),
            video_sha256=sha(video),
            parts=[
                dict(
                    text="开头", sha256="a", start=0, end=mid - 4800, following_gap=4800
                ),
                dict(
                    text="结尾",
                    sha256="b",
                    start=mid,
                    end=samples - 3840,
                    following_gap=3840,
                ),
            ],
        )

    def audit(self, info):
        save(self.folder / "mix.json", info)
        meter = Mock()
        meter.embed.side_effect = lambda y: self.other if y[-1] == 0.5 else self.anchor
        meter.recognize.side_effect = ["开头", "结尾"]
        plan = [
            (
                None,
                dict(
                    spoken_text=text,
                    sha256=key,
                    seconds=3,
                    elapsed=1,
                    trace=dict(eos=True, qtt=dict(actual="test", fallbacks=[])),
                ),
            )
            for text, key in [("开头", "a"), ("结尾", "b")]
        ]
        with (
            patch.object(report, "read_plan", return_value=plan),
            patch.object(report, "level", return_value=(-19.0, -2.0)),
            patch.object(report, "pitch", return_value=120.0),
        ):
            return report.audit(self.work, self.folder, meter, self.anchor, self.anchor)

    def test_short_clips_do_not_invent_adjacent_scores(self):
        for seconds in (8, 10, 15, 19):
            with self.subTest(seconds=seconds):
                result, vectors, _ = self.audit(self.receipt(seconds * RATE))
                self.assertEqual(len(vectors), 1)
                self.assertIsNone(result["scores"]["adjacent"])
                self.assertIsNone(result["scores"]["first_last"])
                self.assertNotIn("speaker drift", result["flags"])
                self.assertEqual(result["windows"][-1]["end_s"], seconds)

    def test_overlap_at_tail_is_scored_only_once(self):
        result, vectors, _ = self.audit(self.receipt(97 * RATE + RATE // 30))
        self.assertEqual(result["windows"][-1]["end_s"], 97.033)
        self.assertEqual(result["scores"]["weakest_start_s"], 87.033)
        self.assertEqual(result["scores"]["all_windows_min"], 0)
        self.assertIn("review against holdout", result["flags"])
        self.assertEqual(len(vectors), 9)
        self.assertEqual(result["scores"]["holdout"]["min"], 1)
        self.assertEqual(result["scores"]["adjacent"]["mean"], 1)

    def test_legacy_windows(self):
        result, vectors, _ = self.audit(self.receipt(90 * RATE))
        self.assertEqual(
            [w["start_s"] for w in result["windows"]], list(range(0, 81, 5))
        )
        self.assertEqual(len(vectors), 9)
        self.assertEqual(result["scores"]["weakest_start_s"], 80)
        self.assertIn("speaker drift", result["flags"])

    def test_wrong_sample_count_frame_and_video_length(self):
        with self.assertRaisesRegex(ValueError, "成品时间轴"):
            self.audit(self.receipt(8 * RATE) | dict(samples=7 * RATE))
        with self.assertRaisesRegex(ValueError, "成品时间轴"):
            self.audit(self.receipt(8 * RATE + 1))
        with self.assertRaisesRegex(ValueError, "剪辑音频格式"):
            self.audit(self.receipt(8 * RATE, video_delta=-1))

    def test_tail_can_only_round_up_to_the_next_frame(self):
        info = self.receipt(8 * RATE)
        gap = RATE * 600 // 1000 + RATE // 30 - 1
        info["parts"][-1].update(end=info["samples"] - gap, following_gap=gap)
        self.audit(info | dict(tail_ms=600))
        for tail_ms in (599, 634):
            with self.assertRaisesRegex(ValueError, "片尾停顿"):
                self.audit(info | dict(tail_ms=tail_ms))

    def test_missing_gap_and_truncated_tail(self):
        for change in (
            dict(start=4 * RATE + 1),
            dict(following_gap=3839),
            dict(following_gap=3841),
            dict(end=8 * RATE, following_gap=0),
        ):
            with self.subTest(change=change):
                info = self.receipt(8 * RATE)
                info["parts"][-1].update(change)
                with self.assertRaisesRegex(ValueError, "时间轴"):
                    self.audit(info)
