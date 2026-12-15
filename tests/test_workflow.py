"""Contract tests. Optional VDS_FIXTURE points only to the ENGINEERING_TEST_ONLY workspace."""

import io
import os
import shutil
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

from studio import assets, domain, engine
from studio import server as v
from studio.runtime import sha

FIXTURE = os.getenv("VDS_FIXTURE")


class InputTests(unittest.TestCase):
    def test_rules(self):
        for raw in (
            '{"GPU":"g","GPU":"h"}',
            '{"version":"1"}',
            '{"x":" "}',
            '{"":"x"}',
            "{}",
        ):
            with self.assertRaises(ValueError):
                v.rules(v.parse(raw))
        self.assertEqual(
            v.spec("甲A B A _A AB a", {"A": "B", "B": "C", "A B": "L"})["spoken_text"],
            "甲L B _A AB a",
        )
        self.assertEqual(
            v.spec("AMD RDNA 3 的GEMM Radeon", engine.DICT)["spoken_text"],
            "AMD，RDNA 3 的gemm Ray-dee-on",
        )
        self.assertEqual(len(domain.occurrences(v.EXAMPLE["tests"][2])), 32)

    def test_example(self):
        # Hash the parsed, canonical F01 example approved in VoiceDesignPRD §6.
        import hashlib
        import json

        raw = json.dumps(engine.EXAMPLE, sort_keys=True, ensure_ascii=False).encode()
        self.assertEqual(
            hashlib.sha256(raw).hexdigest(),
            "d01e1417710a475a3e9ae59255ad55c392a0215b6b20acd4ac58f85745a97f64",
        )


@unittest.skipUnless(FIXTURE, "requires isolated real VDS engineering recordings")
class WorkflowTests(unittest.TestCase):
    def setUp(self):
        source = Path(FIXTURE)
        state = v.load(source / "workspace.json")
        p = state["voices"][state["active"]]
        self.assertEqual(p["name"], "ENGINEERING_TEST_ONLY")
        self.p = p
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        shutil.copytree(source / "media", self.root / "media")
        for mod, k, x in (
            (v, "ROOT", self.root),
            (assets, "ROOT", self.root),
            (v, "STATE", self.root / "workspace.json"),
            (engine, "MEDIA", self.root / "media"),
            (v, "state", state),
        ):
            m = patch.object(mod, k, x)
            m.start()
            self.addCleanup(m.stop)

    def test_review_and_invalidation(self):
        p = self.p
        self.assertFalse(v.summary(p)["ready"])
        with self.assertRaises(ValueError):
            v.action(dict(action="approve", confirm=True))
        before = p["results"]["0"]["sha256"]
        v.action(dict(action="resolve", decision="best"))
        self.assertEqual(set(p["results"]), {"0"})
        self.assertEqual(before, p["results"]["0"]["sha256"])
        self.assertEqual(p["dictionary"]["replacements"]["GEMM"], "gem")
        self.assertEqual(engine.DICT["replacements"]["GEMM"], "gemm")
        self.assertEqual(sum(x.get("status") == "STALE" for x in p["history"]), 2)
        v.action(dict(action="edit", fields=dict(transcript="修订转录")))
        self.assertFalse(p["results"] or p["confirmed"] or p["identity"])

    def test_reference(self):
        p = self.p
        k = p["selected"]
        with patch.object(v, "available", return_value=False):
            with self.assertRaisesRegex(ValueError, "试读新稿模型"):
                v.action(dict(action="fix", confirm=[True] * 3))
        self.assertEqual(k, p["selected"])
        v.path(k).write_bytes(b"broken")
        with self.assertRaisesRegex(ValueError, "校验失败"):
            v.reference(p)

    def test_immutable_fixture(self):
        # Simulated UI input on a disposable copy only. No approval call or production write.
        p = self.p
        for k, r in p["results"].items():
            terms = {
                str(i) + "-" + t: 1
                for t, positions in domain.occurrences(r["display_text"]).items()
                for i in positions
            }
            v.action(
                dict(
                    action="review",
                    key=k,
                    sha=r["sha256"],
                    review=dict(
                        answers=[1] * 3, complete=True, pause=True, terms=terms
                    ),
                )
            )
        self.assertTrue(v.summary(p)["ready"])
        p["status"] = "APPROVED"
        folder = self.root / v.snapshot(p)
        before = {f: sha(f) for f in folder.rglob("*") if f.is_file()}
        with self.assertRaises(ValueError):
            v.action(dict(action="edit", fields=dict(name="overwrite")))
        v.action(dict(action="copy"))
        v.action(dict(action="edit", fields=dict(name="new")))
        self.assertEqual(p["name"], "ENGINEERING_TEST_ONLY")
        self.assertEqual({f: sha(f) for f in before}, before)
        self.assertNotEqual(v.active()["status"], "APPROVED")

    def test_archive(self):
        raw = (self.root / (v.package(self.p, "identity") + ".zip")).read_bytes()
        self.assertFalse(v.unpack(raw).get("identity"))
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            files = {k: z.read(k) for k in z.namelist()}
        for key, content in (
            ("../outside", b"x"),
            ("reference.wav", b"x"),
            (
                "manifest.json",
                files["manifest.json"].replace(v.REVS["Base"].encode(), b"wrong"),
            ),
            ("review.json", b"{}"),
        ):
            buf = io.BytesIO()
            with zipfile.ZipFile(buf, "w") as z:
                for k, data in (files | {key: content}).items():
                    z.writestr(k, data)
            with self.assertRaises(ValueError):
                v.unpack(buf.getvalue())
        self.assertFalse((self.root / "outside").exists())
