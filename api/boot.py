import os
import subprocess
import sys
from pathlib import Path


def configure():
    env = os.environ
    for name in ("ENV", "DATABASE_URL", "SECRET_KEY", "FRONTEND_ORIGIN"):
        if not env.get(name):
            raise SystemExit(f"Missing required setting: {name}")
    if env["ENV"] == "development":
        if ":GENERATE@" in env["DATABASE_URL"]:
            password = Path("/run/catalog/database").read_text().strip()
            env["DATABASE_URL"] = env["DATABASE_URL"].replace(
                ":GENERATE@", f":{password}@"
            )
        if env["SECRET_KEY"] == "GENERATE":
            env["SECRET_KEY"] = Path("/run/catalog/signing").read_text().strip()
    elif (
        "GENERATE" in (env["SECRET_KEY"], env.get("POSTGRES_PASSWORD"))
        or ":GENERATE@" in env["DATABASE_URL"]
    ):
        raise SystemExit("Production requires explicit credentials")


if __name__ == "__main__":
    configure()
    subprocess.run(["alembic", "upgrade", "head"], check=True)
    subprocess.run([sys.executable, "seed_catalog.py"], check=True)
    # A network outage must not prevent the rest of the site coming online.
    if os.getenv("AI_MODE", "mock") == "mock":
        subprocess.run([sys.executable, "reindex.py"], check=True)
    else:
        print("Live AI enabled. Run python reindex.py to refresh existing courses.")
    os.execvp(
        "uvicorn",
        [
            "uvicorn",
            "main:app",
            "--host",
            "0.0.0.0",
            "--port",
            "8000",
            "--no-access-log",
            "--log-level",
            "warning",
        ],
    )
