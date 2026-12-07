"""Install Fly-in development dependencies."""

import importlib.util
import subprocess
import sys
from typing import List


def main() -> int:
    """Install missing dependencies and verify they are importable."""
    required: List[str] = ["flake8", "mypy", "pytest"]
    missing: List[str] = [
        package
        for package in required
        if importlib.util.find_spec(package) is None
    ]
    if not missing:
        return 0

    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "pip",
            "install",
            "--disable-pip-version-check",
            "--user",
            *missing,
        ],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        check=False,
    )
    still_missing: List[str] = [
        package
        for package in missing
        if importlib.util.find_spec(package) is None
    ]
    if still_missing:
        sys.stderr.write(result.stderr)
        return result.returncode or 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
