"""Export a deterministic schema; run in the backend project environment."""

import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
from app.core import env_keys

for key in (env_keys.APP_VERSION, env_keys.CORS_ORIGINS):
    os.environ.pop(key, None)

from app.main import create_app

print(json.dumps(create_app().openapi(), sort_keys=True, indent=2))
