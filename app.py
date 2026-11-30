"""Vercel entrypoint for the packaged CareLoop demo."""

import os
import sys
from pathlib import Path

root = Path(__file__).resolve().parent
os.environ.setdefault("CARELOOP_WEB_DIST", str(root / "apps/web/dist"))
os.environ.setdefault("CARELOOP_DEMO_ENABLED", "1")
sys.path.insert(0, str(root / "backend"))

from careloop.api.main import app as app
