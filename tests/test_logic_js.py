"""The review and home pages share rewalk/static/logic.js; its pure functions are checked with Node."""
import re
import shutil
import subprocess
from pathlib import Path

import pytest

HERE = Path(__file__).parent
UNSAFE = re.compile(r"\.(innerHTML|outerHTML)\s*=|insertAdjacentHTML\s*\(|document\.write\s*\(")


@pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")
def test_logic_js_passes_its_node_check():
    r = subprocess.run(["node", str(HERE / "js" / "logic_check.js")], capture_output=True, text=True)
    assert r.returncode == 0 and "logic ok" in r.stdout, r.stdout + r.stderr


def test_static_pages_never_put_server_text_in_with_innerhtml():
    files = list((HERE.parent / "rewalk" / "static").glob("*"))
    assert files
    for f in files:
        assert not UNSAFE.search(f.read_text(encoding="utf-8")), f.name
