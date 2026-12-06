"""Basic smoke test to verify CLI startup and graceful EXIT."""

import subprocess
import sys


def test_cli_exits_cleanly() -> None:
    """Verify the CLI exits with status 0 when given EXIT."""
    result = subprocess.run(
        [sys.executable, "main.py"],
        input="EXIT\n",
        text=True,
        capture_output=True,
        check=False,
    )
    assert result.returncode == 0
    assert result.stdout == ""
