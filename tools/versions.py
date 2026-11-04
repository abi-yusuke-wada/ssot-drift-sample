"""Print the versions used for verification without host identity details."""

import subprocess

for command in [
    ["python3", "--version"],
    ["node", "--version"],
    ["npm", "--version"],
    ["uv", "--version"],
    ["tofu", "version"],
    ["web/node_modules/.bin/tsc", "--version"],
    ["backend/.venv/bin/python", "-c", "import importlib.metadata as m; print('FastAPI',m.version('fastapi')); print('Pydantic',m.version('pydantic')); print('mutmut',m.version('mutmut'))"],
]:
    subprocess.run(command, check=True)
