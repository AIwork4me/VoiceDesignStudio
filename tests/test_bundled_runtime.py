import hashlib
import os
import unittest
from importlib.util import find_spec
from pathlib import Path
from unittest.mock import patch

from studio import engine, runtime


class BundleTests(unittest.TestCase):
    def test_source_and_acceleration_default(self):
        root = engine.HERE / "qtt_runtime"
        manifest = runtime.load(root / "source.json")
        self.assertEqual(manifest["commit"], "97b588fa7628558c7286a658416bd51929b4cb9a")
        self.assertEqual(
            {
                f.name: hashlib.sha256(
                    f.read_bytes().replace(b"\r\n", b"\n")
                ).hexdigest()
                for f in root.glob("*.py")
            },
            manifest["sha256"],
        )
        self.assertIn(
            f'CORE_SHA = "{manifest["sha256"]["core.py"]}"',
            (root / "gfx1152.py").read_text(encoding="utf8"),
        )
        with patch.dict(os.environ, clear=True):
            self.assertEqual(Path(find_spec("qtt_runtime").origin).parent, root)
            self.assertEqual(runtime.acceleration_mode(), "auto")
