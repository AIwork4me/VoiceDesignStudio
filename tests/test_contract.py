"""Fast contribution checks with no GPU, weights, network services or user data."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from unittest.mock import patch

from studio import domain, engine, runtime

from .browser import get, server, url


class RuntimeTests(unittest.TestCase):
    def test_library_pin(self):
        pins = (
            (engine.HERE / "requirements/windows-gfx1151.txt").read_text().splitlines()
        )
        self.assertEqual(
            [s for s in pins if s.startswith("qwen-tts")], ["qwen-tts==0.1.1"]
        )
        self.assertEqual(runtime.QWEN_VERSION, "0.1.1")
        with (
            patch.object(runtime, "version", return_value="0.1.2"),
            self.assertRaises(RuntimeError),
        ):
            runtime.check_version()

    def test_seed_and_count_limits(self):
        for k, x in (("count", 6), ("seed", 2**32), ("seed", True), ("seed", -1)):
            with self.subTest(k=k, x=x), self.assertRaises(ValueError):
                domain.check_params(domain.blank() | {k: x})

    def test_only_matching_reviews_expire(self):
        p = domain.blank()
        for i, t in enumerate(p["tests"]):
            p["results"][str(i)] = engine.spec(t, p["dictionary"])
            p["reviews"][str(i)] = {"note": "test"}
        domain.update_dictionary(
            p, engine.rules(p["dictionary"]) | {"GEMM": "new input"}
        )
        self.assertEqual(set(p["results"]), {"0"})
        self.assertEqual(set(p["reviews"]), {"0"})
        self.assertEqual([x["status"] for x in p["history"]], ["STALE", "STALE"])

    def test_unreviewed_drafts_and_per_occurrence_coverage(self):
        self.assertFalse(domain.summary(domain.blank())["ready"])
        self.assertEqual(domain.occurrences("GPU2 GPU和GPU。"), {"GPU": [5, 9]})

    def test_media_ids(self):
        for name in ("../voice", "a" * 23, "A" * 24, "0" * 24 + ".wav"):
            with self.assertRaises(ValueError):
                engine.path(name)


class LocalServiceTests(unittest.TestCase):
    def post(self, q, status=200, origin=url):
        req = urllib.request.Request(
            url + "/do",
            json.dumps(q).encode(),
            headers={"Origin": origin, "X-VDS": "1"},
        )
        try:
            r = urllib.request.urlopen(req, timeout=4)
        except urllib.error.HTTPError as error:
            r = error
        with r:
            self.assertEqual(r.status, status)
            return json.load(r)

    def test_import_does_not_open_personal_workspace(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            sentinel = root / "workspace.json"
            sentinel.write_bytes(b"unreadable private draft")
            for location in (root, root / "missing"):
                subprocess.run(
                    [sys.executable, "-c", "import studio.server"],
                    check=True,
                    env=os.environ
                    | {"VDS_HOME": str(location), "VDS_MODELS": str(root / "models")},
                )
            self.assertEqual(sentinel.read_bytes(), b"unreadable private draft")
            self.assertEqual(list(root.iterdir()), [sentinel])

    def test_save_restart_and_failed_action_rollback(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            env = {"VDS_MODELS": str(folder / "empty")}
            text = "  A calm voice.\n技术 🌱  "
            with server(folder, **env):
                self.post({"action": "new"}, 403, "https://example.org")
                self.post({"action": "edit", "fields": {"description": text}})
                self.post({"action": "step", "step": 5}, 400)
                self.post({"action": "dictionary", "raw": '{"AMD":"1","AMD":"2"}'}, 400)
                self.post({"action": "design"}, 400)
                self.assertEqual(get()["p"]["step"], 1)
            with server(folder, **env):
                self.assertEqual(get()["p"]["description"], text)
                self.assertFalse(get()["p"]["candidates"])
                self.assertFalse(get()["ready"])
