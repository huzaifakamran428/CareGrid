"""Run one managed, autonomous background worker for explicitly enabled NGOs."""
import json
import time
from django.core.management.base import BaseCommand, CommandError
from django.db import close_old_connections, OperationalError
from rest_framework.exceptions import APIException
from services.finance_service.apps.live_workflows import agent
from ai_services.fundraising_service.video import check_tools
from ...supervisor import require_portal, schedule_due, claim_next, process


class Command(BaseCommand):
    help = "Wake and process durable fundraising scans for all opted-in NGOs."

    def add_arguments(self, parser):
        parser.add_argument("--watch", action="store_true")
        parser.add_argument("--poll", type=int, default=5)
        parser.add_argument("--max-jobs", type=int, default=20)
        parser.add_argument("--role", choices=("combined", "scheduler", "worker"), default="combined")
        parser.add_argument("--check", action="store_true")

    def handle(self, *args, **opts):
        if not 2 <= opts["poll"] <= 60 or not 1 <= opts["max_jobs"] <= 100:
            raise CommandError("Use --poll 2–60 and --max-jobs 1–100.")
        try:
            require_portal()
            if opts["role"] != "scheduler":
                agent.private_root()
                check_tools()
                from langgraph.graph import StateGraph  # noqa: F401
        except Exception as exc:
            raise CommandError("Supervisor preflight failed: " + type(exc).__name__ + ". Check PostgreSQL, private media root, LangGraph, FFmpeg/ffprobe, fonts and eSpeak NG (Urdu).") from None
        if opts["check"]:
            self.stdout.write(self.style.SUCCESS("Supervisor preflight passed."))
            return
        self.stdout.write(f"Fundraising supervisor started ({opts['role']}). No approval or publishing actions.")
        try:
            while True:
                close_old_connections()
                try:
                    if opts["role"] != "worker":
                        queued = schedule_due()
                        if queued:
                            self.stdout.write(f"Queued scans: {queued}")
                    if opts["role"] != "scheduler":
                        for _ in range(opts["max_jobs"]):
                            claim = claim_next()
                            if claim is None:
                                break
                            self.stdout.write(json.dumps(process(claim), default=str))
                            close_old_connections()
                except OperationalError:
                    # Persistent lease makes a restart safe. Do not disclose connection strings or provider responses.
                    self.stderr.write("Database temporarily unavailable; retrying the scheduler after backoff.")
                    close_old_connections()
                    if not opts["watch"]:
                        raise CommandError("Database temporarily unavailable.")
                    time.sleep(30)
                    continue
                if not opts["watch"]:
                    return
                time.sleep(opts["poll"])
        except KeyboardInterrupt:
            self.stdout.write("Supervisor stopped.")
        except APIException as exc:
            raise CommandError("Supervisor authorization or source check failed: " + type(exc).__name__) from None
