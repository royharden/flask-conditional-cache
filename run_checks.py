"""Offline checks plus one required, isolated always-200 mutation."""

from contextlib import ExitStack
from importlib.metadata import version
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch


def run_suite():
    assert version("Flask") == "3.1.2", "STOP: release/package mismatch"
    # Install guards before importing companion or tests. No sockets/listeners.
    with ExitStack() as stack:
        guards = [
            stack.enter_context(patch(target, side_effect=AssertionError("network/listener forbidden")))
            for target in ("socket.socket", "flask.Flask.run", "werkzeug.serving.run_simple")
        ]
        suite = unittest.defaultTestLoader.discover(str(Path(__file__).parent), "test_catalog.py")
        result = unittest.TextTestRunner(verbosity=2).run(suite)
        for guard in guards:
            guard.assert_not_called()
    return result.wasSuccessful()


def main():
    if not run_suite():
        return 1
    if sys.argv[1:] == ["--suite-only"]:
        return 0
    root = Path(__file__).resolve().parent
    with tempfile.TemporaryDirectory(prefix="mutant-", dir=root) as directory:
        target = Path(directory)
        for name in ("catalog.py", "test_catalog.py", "run_checks.py"):
            shutil.copyfile(root / name, target / name)
        source = (target / "catalog.py").read_text(encoding="utf-8-sig")
        branch = "if supplied == quoted_etag:"
        assert source.count(branch) == 1
        (target / "catalog.py").write_text(source.replace(branch, "if False:"), encoding="utf-8")
        child = subprocess.run(
            [sys.executable, "-B", str(target / "run_checks.py"), "--suite-only"],
            cwd=target, capture_output=True, text=True, timeout=30,
        )
        output = child.stdout + child.stderr
        print(output, end="")
        assert child.returncode == 1, "always-200 mutant survived or runner errored"
        assert "FAIL: test_matching_etag_returns_empty_304" in output
        assert "AssertionError: 200 != 304" in output
        assert "FAILED (failures=1)" in output
    assert not target.exists(), "mutation directory was not cleaned"
    print("PASS: 7 contract tests; offline guards unused; always-200 mutant killed; temporary paths cleaned.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
