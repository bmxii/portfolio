"""Apply the website migrations once before Render starts serving requests."""
import os
import subprocess
import sys


def on_starting(server):
    if os.environ.get("RENDER") != "true":
        return
    if not os.environ.get("DATABASE_URL") or os.environ["DATABASE_URL"].startswith("sqlite"):
        raise RuntimeError("Set a persistent DATABASE_URL before deploying to Render.")
    server.log.info("Checking BmXII contact schema before starting workers")
    subprocess.run([sys.executable, "-m", "flask", "--app", "app", "db", "upgrade"], check=True)
