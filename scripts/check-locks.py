"""Regenerate the npm lock in an isolated directory and compare its bytes."""

from pathlib import Path
import os
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
subprocess.run([os.environ.get("UV", "uv"), "lock", "--project", "backend", "--check"], cwd=ROOT, check=True)
with tempfile.TemporaryDirectory(prefix="ssot-lock-") as scratch:
    directory = Path(scratch)
    for name in ("package.json", "package-lock.json"):
        shutil.copyfile(ROOT / "web" / name, directory / name)
    subprocess.run(["npm", "install", "--package-lock-only", "--ignore-scripts", "--no-audit", "--no-fund", "--offline"], cwd=directory, check=True)
    if (directory / "package-lock.json").read_bytes() != (ROOT / "web/package-lock.json").read_bytes():
        raise SystemExit("npm lock drift: regenerate web/package-lock.json")
print("Dependency locks: PASS")
