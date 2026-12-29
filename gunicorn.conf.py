"""Keep the public site available if the persistent contact store is offline."""
import os
import subprocess
import sys


def on_starting(server):
    if os.environ.get("RENDER") != "true":
        return
    os.environ["CONTACT_STORE_READY"] = "0"
    if os.getenv("CONTACT_DELIVERY") == "google":
        server.log.info("Using Google mail delivery without PostgreSQL")
        return
    url = os.getenv("DATABASE_URL", "")
    if not url.startswith(("postgresql://", "postgresql+psycopg://", "postgresql+psycopg2://")):
        server.log.error("Persistent PostgreSQL configuration missing. Using email drafts.")
        return
    try:
        subprocess.run([sys.executable, "-m", "flask", "--app", "app", "db", "upgrade"],
                       env=dict(os.environ, PGCONNECT_TIMEOUT="6"), check=True, timeout=25)
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired):
        server.log.error("Contact schema unavailable. Using email drafts until restart.")
        return
    os.environ["CONTACT_STORE_READY"] = "1"
    server.log.info("Contact schema ready")
