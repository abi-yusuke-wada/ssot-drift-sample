"""Run a command and retain its stdout, stderr and exit status verbatim."""

from pathlib import Path
import re
import shlex
import subprocess
import sys

name, *command = sys.argv[1:]
if not re.fullmatch(r"[a-z0-9-]+", name) or not command:
    raise SystemExit("usage: python3 tools/record.py <log-name> <command> ...")
results = Path("results")
results.mkdir(exist_ok=True)
(results / f"{name}.command.txt").write_text(shlex.join(command) + "\n")
with (results / f"{name}.stdout.log").open("wb") as stdout:
    with (results / f"{name}.stderr.log").open("wb") as stderr:
        result = subprocess.run(command, stdout=stdout, stderr=stderr)
(results / f"{name}.exit-code.txt").write_text(str(result.returncode) + "\n")
print((results / f"{name}.stdout.log").read_text(), end="")
print((results / f"{name}.stderr.log").read_text(), end="", file=sys.stderr)
raise SystemExit(result.returncode)
