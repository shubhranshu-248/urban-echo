"""Vercel entrypoint. Vercel looks for a FastAPI instance named `app` in app.py.

The real application lives in src/urban_echo; this shim only puts src/ on the path.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "src"))

from urban_echo.main import app  # noqa: E402

__all__ = ["app"]
