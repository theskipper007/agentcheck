"""Vercel entrypoint for the `api` service.

Serverless functions have no database to read, so the first request on each
instance rebuilds the deterministic demo history into /tmp (about a second).
Set AGENTCHECK_DB to a real database path to serve stored runs instead.
"""

from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

DB = Path(os.environ.setdefault("AGENTCHECK_DB", str(Path(tempfile.gettempdir()) / "agentcheck-demo.db")))
# The web report is its own service here; the API serves only /api/*.
os.environ.setdefault("AGENTCHECK_WEB", str(ROOT / ".no-web"))

if not DB.exists():
    from agentcheck.demo import build_demo

    build_demo(DB, ROOT / "examples" / "invoice" / "suite.yaml")

from agentcheck.api import app  # noqa: E402

__all__ = ["app"]
