import sys
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))
from lecturer_repro import replay  # noqa: E402


class ReplayContractTests(unittest.TestCase):
    def test_published_reference_and_frozen_sample(self):
        data = replay.load_contract()
        self.assertEqual(data["reference_seconds"], 3.02)
        self.assertEqual(len(data["model_files"]), 11)
        self.assertEqual(data["sample_audio"]["seconds"], 48.16)
        self.assertEqual(
            data["reference_sha256"],
            "d300e1e629c0671b7e5dfffdd4d12dd0db931c19eb391d5f21d02a90254e5cd8",
        )
        self.assertEqual(
            data["sample_audio"]["sha256"],
            "32ee4ec0bf01898019db1fcc0942be5b004b8c4e637278edd3893f48d09d4e96",
        )
        self.assertEqual(
            data["sample_audio"]["pcm_sha256"],
            "15e35c9fc42ad8e6f28d1cfb360b4c5855fc2a0bbc4398078c6feedf93d25fca",
        )
        self.assertEqual(data["icl_mode"], False)
        self.assertEqual(data["x_vector_only_mode"], True)
        self.assertEqual(data["seed"], 20261232)
        self.assertEqual(data["settings"]["temperature"], 1.0)
        self.assertEqual(data["settings"]["subtalker_temperature"], 1.0)

    def test_all_expected_model_files_are_pinned(self):
        expected = replay.load_contract()["model_files"]
        self.assertEqual(len(expected), 11)
        for name in (
            "config.json",
            "model.safetensors",
            "speech_tokenizer/config.json",
            "speech_tokenizer/model.safetensors",
        ):
            self.assertEqual(len(expected[name]), 64)

    def test_invalid_or_incomplete_model_dir_is_rejected(self):
        with self.assertRaises(ValueError):
            replay.check_model_snapshot(
                Path(".missing-snapshot-lecturer-repro"), replay.load_contract()
            )

    def test_other_command_line_settings_are_not_silently_allowed(self):
        args = replay.build_parser().parse_args(["--models", ".", "--out", "new.wav"])
        self.assertEqual(args.device, "cuda:0")
        self.assertFalse(hasattr(args, "temperature"))
        self.assertEqual(args.attn, "sdpa")

    def test_invalid_reference_is_not_considered_ok(self):
        with self.assertRaises(ValueError):
            replay.verify(
                Path("voice-gallery/lecturer-male-engineers/body.txt"),
                replay.load_contract()["reference_sha256"],
                "reference",
            )

    def test_cpu_with_bfloat16_is_refused_without_model_load(self):
        args = replay.build_parser().parse_args(
            ["--models", str(REPO), "--out", "new.wav", "--device", "cpu"]
        )
        with self.assertRaises(ValueError):
            replay.check_device(args)

    def test_original_role_was_not_overwritten(self):
        self.assertNotEqual(
            replay.digest(replay.ROOT / "voice-gallery/male-engineers/sample.wav"),
            replay.digest(replay.GALLERY / "sample.wav"),
        )


if __name__ == "__main__":
    unittest.main()
