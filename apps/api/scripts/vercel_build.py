"""Runs on Vercel after dependencies install: apply migrations, then load reference data.

Keeping this in the deploy means the database schema always matches the deployed code,
and the database password never has to leave Vercel's environment variables.
"""

import os
import subprocess
import sys
from pathlib import Path

API_DIR = Path(__file__).resolve().parent.parent


def main() -> None:
    if not os.environ.get("UE_DATABASE_URL"):
        print("UE_DATABASE_URL is not set; skipping migrations.")
        return
    env = {**os.environ, "PYTHONPATH": str(API_DIR / "src")}
    for cmd in (
        [sys.executable, "-m", "alembic", "upgrade", "head"],
        [sys.executable, "scripts/seed.py"],
    ):
        print("$", " ".join(cmd[1:]), flush=True)
        subprocess.run(cmd, cwd=API_DIR, env=env, check=True)  # noqa: S603


if __name__ == "__main__":
    main()
