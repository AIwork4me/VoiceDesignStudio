"""Run each browser test against its own loopback service and workspace."""

import json
import os
import socket
import subprocess
import sys
import time
import urllib.request
from contextlib import contextmanager
from pathlib import Path

with socket.socket() as sock:
    sock.bind(("127.0.0.1", 0))
    port = str(sock.getsockname()[1])
url = "http://127.0.0.1:" + port


def get():
    with urllib.request.urlopen(url + "/state", timeout=3) as response:
        return json.load(response)


@contextmanager
def server(root, **env):
    root = Path(root).resolve()
    proc = subprocess.Popen(
        [sys.executable, "voice_design.py"],
        env=os.environ | env | {"VDS_HOME": str(root), "VDS_PORT": port},
    )
    try:
        for _ in range(100):
            if proc.poll() is not None:
                raise RuntimeError("Test service exited")
            try:
                state = get()
                if (
                    state.get("application") != "VoiceDesignStudio"
                    or Path(state["root"]) != root
                ):
                    raise RuntimeError("Unexpected test workspace")
                break
            except OSError:
                time.sleep(0.1)
        else:
            raise TimeoutError("No response from isolated test service")
        yield
    finally:
        proc.terminate()
        proc.wait(timeout=10)


def click(p, a):
    p.locator('[data-action="' + a + '"]').first.click(timeout=5000)
    p.wait_for_timeout(450)
    if p.inner_text("#alert"):
        raise AssertionError(p.inner_text("#alert"))
