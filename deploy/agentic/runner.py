"""One serial CPU worker, explicit tenant IDs, no live operations in pilot."""
import os
import subprocess
import sys
import time
import uuid

actor = os.environ.get("CAREGRID_ACTOR_ID", "")
ngo = os.environ.get("CAREGRID_NGO_ID", "")
try:
    if not actor or not ngo:
        raise ValueError
    uuid.UUID(ngo)
    if not actor.isdecimal():
        uuid.UUID(actor)
except ValueError:
    raise SystemExit("Configure valid CAREGRID_ACTOR_ID and CAREGRID_NGO_ID before starting workers.")

tasks = {"run_fundraising_agent": 300, "run_fundraising_social": 300, "run_fundraising_evaluation": 3600}
last = {name: float("-inf") for name in tasks}
while True:
    for name, seconds in tasks.items():
        if time.monotonic() - last[name] >= seconds:
            last[name] = time.monotonic()
            result = subprocess.run([sys.executable, "manage.py", name, "--actor-id", actor, "--ngo-id", ngo])
            if result.returncode:
                print(name + " failed; check worker logs and authorization.", flush=True)
    time.sleep(60)
