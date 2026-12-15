"""Fast contribution checks with no GPU, weights, network services or user data."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
import urllib.error
import urllib.request
from contextlib import nullcontext
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from studio import domain, engine, runtime

from .browser import get, server, url


class RuntimeTests(unittest.TestCase):
    def test_discover_optional_acceleration(self):
        with (
            patch.dict(os.environ, clear=True),
            patch.object(runtime, "find_spec") as lookup,
        ):
            lookup.return_value = None
            self.assertEqual(runtime.acceleration_mode(), "off")
            lookup.return_value = object()
            self.assertEqual(runtime.acceleration_mode(), "auto")
            os.environ["VDS_QTT"] = "off"
            self.assertEqual(runtime.acceleration_mode(), "off")

    def test_library_pin(self):
        folder = engine.HERE / "requirements"
        pins = (folder / "windows-common.txt").read_text().splitlines()
        for gfx in ("gfx1151", "gfx1152"):
            self.assertEqual(
                (folder / f"windows-{gfx}.txt").read_text().splitlines(),
                [
                    "-r windows-common.txt",
                    f"amd-torch-device-{gfx}==2.14.0+rocm10.2.0",
                    f"rocm-sdk-device-{gfx}==10.2.0",
                ],
            )
            self.assertFalse(any(gfx in line for line in pins))
        self.assertEqual(
            [s for s in pins if s.startswith("qwen-tts")], ["qwen-tts==0.1.1"]
        )
        self.assertEqual(runtime.QWEN_VERSION, "0.1.1")
        with (
            patch.object(runtime, "version", return_value="0.1.2"),
            self.assertRaises(RuntimeError),
        ):
            runtime.check_version()

    def test_backend_is_optional_and_only_auto_can_install(self):
        model = object()
        graph = Mock()
        module = SimpleNamespace(__version__="1.1.0", graph_backend=graph)
        with (
            patch.dict(os.environ, VDS_QTT="off"),
            patch.dict(sys.modules, qtt_runtime=module),
        ):
            with runtime.selected_backend(model) as result:
                self.assertIsNone(result)
            os.environ["VDS_QTT"] = "rocm_graph"
            with self.assertRaises(ValueError), runtime.selected_backend(model):
                pass
            graph.assert_not_called()
            os.environ["VDS_QTT"] = "auto"
            graph.return_value = nullcontext(
                SimpleNamespace(backend="official", reason="unverified")
            )
            with runtime.selected_backend(model) as result:
                self.assertEqual(result.backend, "official")
            graph.assert_called_once_with(model, backend="auto")

    def test_optional_profiles_need_revision_device_and_known_id(self):
        model = SimpleNamespace(model=SimpleNamespace(tts_model_type="base"))
        qtt = Mock()
        qtt.platform_info.return_value = {"gfx": "gfx1152"}
        with patch.object(runtime, "import_module") as load:
            profile = load.return_value
            profile.PROFILE = "860m-f4-v2"
            runtime._auto_backend(qtt, model, None)
            load.assert_not_called()
            actual = runtime._auto_backend(qtt, model, "snapshot")
            self.assertIs(actual, profile.backend.return_value)
            load.assert_called_once_with("qtt_runtime.fused_860m")
            profile.backend.assert_called_once_with(model, "snapshot")
            profile.PROFILE = "860m-f4-v1"
            load.side_effect = [
                ModuleNotFoundError(name="qtt_runtime.fused_860m"),
                profile,
            ]
            self.assertIs(
                runtime._auto_backend(qtt, model, "snapshot"),
                profile.backend.return_value,
            )
            load.assert_called_with("qtt_runtime.checked_860m")
            profile.PROFILE = "860m-f2-v1"
            load.side_effect = [
                ModuleNotFoundError(name="qtt_runtime.fused_860m"),
                ModuleNotFoundError(name="qtt_runtime.checked_860m"),
                profile,
            ]
            actual = runtime._auto_backend(qtt, model, "snapshot")
            self.assertIs(actual, profile.predictor_backend.return_value)
            profile.predictor_backend.assert_called_once_with(model, "snapshot")
            profile.PROFILE = "future"
            load.side_effect = None
            runtime._auto_backend(qtt, model, "snapshot")
            load.side_effect = [
                ModuleNotFoundError(name="qtt_runtime.fused_860m"),
                ModuleNotFoundError(name="qtt_runtime.checked_860m"),
                ModuleNotFoundError(name="qtt_runtime.gfx1152"),
            ]
            runtime._auto_backend(qtt, model, "snapshot")
            load.side_effect = ModuleNotFoundError(name="dependency")
            with self.assertRaises(ModuleNotFoundError):
                runtime._auto_backend(qtt, model, "snapshot")
            qtt.platform_info.return_value = {"gfx": "gfx1100"}
            runtime._auto_backend(qtt, model, "snapshot")
        self.assertEqual(qtt.graph_backend.call_count, 4)
        qtt.graph_backend.assert_called_with(model, backend="auto")

    def test_casting_never_installs_an_860m_talker_graph(self):
        model = SimpleNamespace(model=SimpleNamespace(tts_model_type="voice_design"))
        qtt = Mock()
        qtt.platform_info.return_value = {"gfx": "gfx1152"}
        with patch.object(runtime, "import_module") as load:
            load.return_value.PROFILE = "860m-f2-v1"
            choice = runtime._auto_backend(qtt, model, "snapshot")
            self.assertIs(choice, load.return_value.predictor_backend.return_value)
            load.assert_called_once_with("qtt_runtime.gfx1152")
            load.side_effect = ModuleNotFoundError(name="qtt_runtime.gfx1152")
            runtime._auto_backend(qtt, model, "snapshot")
            qtt.graph_backend.assert_called_once_with(model, backend="official")

    def test_audition_control_bypasses_optional_runtime(self):
        with (
            patch.dict(os.environ, VDS_QTT="auto"),
            patch.dict(sys.modules, qtt_runtime=None),
        ):
            trace = {}
            with runtime.selected_backend(object(), accelerate=False) as selection:
                with runtime.capture_backend(selection, trace):
                    pass
            self.assertEqual(trace["qtt"]["actual"], "official")
            self.assertFalse(trace["qtt"]["fallbacks"])

    def test_predictor_checks_do_not_carry_over_to_a_retry(self):
        stats = dict(profile="860m-f2-v1", replays=0, frame_checks=0, fallbacks=[])
        selection = SimpleNamespace(
            backend="pred_graph", reason="test", info={}, stats=stats
        )
        first, retry = {}, {}
        with runtime.capture_backend(selection, first):
            stats.update(replays=21, frame_checks=1)
        with runtime.capture_backend(selection, retry):
            stats["replays"] += 1
            stats["fallbacks"].append("first frame or RNG mismatch")
        self.assertEqual(first["qtt"]["actual"], "pred_graph")
        self.assertEqual(first["qtt"]["frame_checks"], 1)
        self.assertEqual(first["qtt"]["fallbacks"], [])
        self.assertEqual(retry["qtt"]["actual"], "official")
        self.assertEqual(retry["qtt"]["frame_checks"], 0)
        self.assertEqual(retry["qtt"]["replays"], 1)

    def test_immediate_convolution_counts_are_per_utterance(self):
        stats = dict(profile="860m-f4-v2", replays=0, frame_checks=0, immediate_convs=0)
        selection = SimpleNamespace(
            backend="full_graph", reason="test", info={}, stats=stats
        )
        for count in (8, 6, 0):
            trace = {}
            with runtime.capture_backend(selection, trace):
                stats["immediate_convs"] += count
                stats["replays"] += 28
                stats["frame_checks"] += 1
            self.assertEqual(trace["qtt"]["immediate_convs"], count)
            self.assertEqual(trace["qtt"]["actual"], "full_graph")

    def test_graph_retries_stay_with_their_utterance(self):
        selection = SimpleNamespace(
            backend="rocm_graph",
            reason="test",
            info={},
            stats={"fallbacks": [], "replays": 0},
        )
        a, b, c = {}, {}, {}
        with runtime.capture_backend(selection, a):
            selection.stats["replays"] += 3
            selection.stats["fallbacks"].append("capacity")
        with runtime.capture_backend(selection, b):
            selection.stats["replays"] += 12
        with runtime.capture_backend(selection, c):
            pass
        self.assertEqual(a["qtt"]["actual"], "official")
        self.assertEqual(a["qtt"]["fallbacks"], ["capacity"])
        self.assertEqual(b["qtt"]["actual"], "rocm_graph")
        self.assertEqual(b["qtt"]["replays"], 12)
        self.assertEqual(b["qtt"]["fallbacks"], [])
        self.assertEqual(c["qtt"]["actual"], "official")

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

    def test_default_applies_to_new_voices_only(self):
        with tempfile.TemporaryDirectory() as root, server(root):
            old = get()["p"]
            self.post(dict(action="edit", fields=dict(description="原稿", name="原声")))
            self.post(dict(action="new"))
            state = get()
            self.assertEqual(
                state["p"]["description"], domain.DEFAULT_VOICE["description"]
            )
            self.assertEqual(state["p"]["name"], domain.DEFAULT_VOICE["name"])
            self.assertIn("女工程师", state["p"]["description"])
            self.post(dict(action="open", id=old["id"]))
            self.assertEqual(get()["p"]["description"], "原稿")
            self.assertEqual(get()["p"]["name"], "原声")

    def test_engineer_is_a_fresh_unreviewed_copy(self):
        from studio import gallery

        with tempfile.TemporaryDirectory() as folder, server(folder):
            old = get()["p"]
            with urllib.request.urlopen(url + "/engineer.wav") as res:
                self.assertEqual(res.read(), gallery.sample())
            self.post(dict(action="engineer"))
            current = get()["p"]
            self.assertNotEqual(current["id"], old["id"])
            self.assertEqual(current["step"], 3)
            self.assertEqual(current["transcript"], gallery.TRANSCRIPT)
            self.assertFalse(current.get("confirmed") or current.get("identity"))
            self.assertTrue(gallery.matches(current["candidates"][0]))
            self.assertFalse(get()["job"])
            self.post(dict(action="approve", confirm=True), 400)
            self.post(dict(action="repeat", id=current["selected"]), 400)
            self.post(dict(action="open", id=old["id"]))
            self.assertEqual(get()["p"], old)
            self.post(dict(action="engineer"))
            self.assertNotEqual(get()["p"]["selected"], current["selected"])
            self.assertFalse(get()["ready"])

    def test_acceleration_switch_preserves_draft_and_respects_host_opt_in(self):
        with tempfile.TemporaryDirectory() as folder:
            with server(folder, VDS_QTT="auto"):
                self.assertTrue(get()["acceleration"])
                draft = get()["p"]
                self.post(dict(action="acceleration", enabled="false"), 400)
                self.post(dict(action="acceleration", enabled=False))
                self.assertFalse(get()["acceleration"])
                self.assertEqual(get()["p"], draft)
            with server(folder, VDS_QTT="auto"):
                self.assertFalse(get()["acceleration"])
                self.post(dict(action="acceleration", enabled=True))
                self.assertTrue(get()["acceleration"])
            with server(folder, VDS_QTT="off"):
                self.assertIsNone(get()["acceleration"])
                self.post(dict(action="acceleration", enabled=True), 400)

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
