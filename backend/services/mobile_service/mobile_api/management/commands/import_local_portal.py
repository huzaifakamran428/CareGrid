"""One-time non-destructive import of the existing local SQLite portal into empty PostgreSQL."""
import tempfile
from pathlib import Path
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management import BaseCommand, CommandError, call_command
from django.db import connections, transaction
from mobile_api.models import RegistrationApplication, Beneficiary, MobileSession

class Command(BaseCommand):
    help="Copy existing local portal data to an empty PostgreSQL mobile database; exclude sessions and OTPs."

    def handle(self,*args,**options):
        if not settings.CAREGRID_PORTAL_POSTGRES or connections["default"].vendor!="postgresql":
            raise CommandError("Set CAREGRID_LOCAL_DEV=1 and CAREGRID_PORTAL_POSTGRES=1.")
        source=Path(settings.BASE_DIR)/"mobile.sqlite3"
        if not source.is_file():
            raise CommandError("Existing mobile.sqlite3 not found; no data imported.")
        # Source is opened read-only. Both source and target must be migrated to this revision first.
        alias="legacy_sqlite"
        config=dict(connections.databases["default"])
        config.update(ENGINE="django.db.backends.sqlite3",NAME=source.as_uri()+"?mode=ro",USER="",PASSWORD="",HOST="",PORT="",OPTIONS={"uri":True})
        connections.databases[alias]=config
        try:
            with transaction.atomic(using="default"):
                with connections["default"].cursor() as cursor:
                    cursor.execute("SELECT pg_advisory_xact_lock(772018012)")
                if get_user_model().objects.exists() or RegistrationApplication.objects.exists() or Beneficiary.objects.exists() or MobileSession.objects.exists():
                    raise CommandError("Target already contains portal records. Refusing to overwrite or duplicate data.")
                with tempfile.TemporaryDirectory(prefix="caregrid-import-") as tmp:
                    fixture=Path(tmp)/"portal.json"
                    call_command("dumpdata","auth","mobile_api",database=alias,exclude=["auth.permission","mobile_api.emailchallenge","mobile_api.mobilesession"],use_natural_foreign_keys=True,output=str(fixture),verbosity=0)
                    call_command("loaddata",str(fixture),database="default",verbosity=0)
                counts=(get_user_model().objects.count(),RegistrationApplication.objects.count(),Beneficiary.objects.count())
                if counts!=(get_user_model().objects.using(alias).count(),RegistrationApplication.objects.using(alias).count(),Beneficiary.objects.using(alias).count()):
                    raise CommandError("Record count mismatch; import rolled back.")
            self.stdout.write(self.style.SUCCESS(f"Imported users={counts[0]}, applications={counts[1]}, beneficiaries={counts[2]}. Old sessions were not copied."))
        finally:
            connections[alias].close()
