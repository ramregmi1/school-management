"""Local-only launch helper. Does not overwrite an existing installation."""

import os, subprocess, sys, threading, webbrowser, shutil, io
from pathlib import Path

os.chdir(Path(__file__).parent)
if os.getenv("PGHOST"):
    sys.exit("Use manage.py or Docker for a configured database.")
if not Path("web/dist/index.html").exists():
    npm = shutil.which("npm")
    if not npm:
        sys.exit("Build the UI with Node.js or use the release ZIP.")
    subprocess.run([npm, "ci"], cwd="web", check=True)
    subprocess.run([npm, "run", "build"], cwd="web", check=True)
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "campus.settings")
import django

django.setup()
from django.core.management import call_command
from django.contrib.auth.models import User

call_command("migrate", interactive=False)
if not User.objects.exists():
    output = io.StringIO()
    pilots = [p for p in (Path("campus.db"), Path("legacy/campus.db")) if p.exists()]
    if len(pilots) > 1:
        sys.exit("Select a single pilot database. See README.")
    if pilots:
        call_command("import_pilot", str(pilots[0]), stdout=output)
    else:
        call_command("demo", stdout=output)
    path = Path("portal.keys")
    if path.exists():
        path = Path("portal-" + os.urandom(4).hex() + ".keys")
    path.write_text(output.getvalue(), encoding="utf8")
    path.chmod(0o600)
    print("New local accounts in", path)
print(
    "Open http://127.0.0.1:8765/ and use your local .keys file. Keep this window open.",
    flush=True,
)
if not os.getenv("NO_BROWSER"):
    threading.Timer(3, webbrowser.open, args=["http://127.0.0.1:8765"]).start()


def scheduler():
    from academics.tasks import tick
    from django.db import close_old_connections
    import time, logging

    while True:
        time.sleep(30)
        close_old_connections()
        try:
            tick()
        except Exception:
            logging.exception("Reminder sweep failed")


threading.Thread(target=scheduler, daemon=True).start()
call_command("runserver", "127.0.0.1:8765", use_reloader=False)
