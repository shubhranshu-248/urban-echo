"""Runs on Vercel after dependencies install: migrations, reference data, demo data.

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
    # Labelled synthetic demo data for Echo Nagar, added once. Set UE_SEED_DEMO=0 to skip.
    # A failure here must not block a deploy, so it only warns.
    if os.environ.get("UE_SEED_DEMO", "1") != "0":
        cmd = [sys.executable, "scripts/scenario.py", "seed-demo"]
        print("$", " ".join(cmd[1:]), flush=True)
        if subprocess.run(cmd, cwd=API_DIR, env=env, check=False).returncode:  # noqa: S603
            print("WARNING: demo data could not be added.", flush=True)


if __name__ == "__main__":
    main()
