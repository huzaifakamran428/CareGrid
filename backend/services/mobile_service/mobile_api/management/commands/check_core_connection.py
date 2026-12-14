"""Non-mutating verification of the configured PostgreSQL schema and read-only grants."""
from uuid import UUID, uuid4
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import connections, DatabaseError
from mobile_api import core

class Command(BaseCommand):
    help = "Verify mobile and core PostgreSQL connectivity without displaying personal data."

    def add_arguments(self, parser):
        parser.add_argument("--identity", type=UUID, help="Optional synthetic core auth UUID to verify.")

    def handle(self, *args, **options):
        if not settings.CAREGRID_SHARED_CORE:
            raise CommandError("Select shared PostgreSQL mode; unset CAREGRID_SQLITE.")
        try:
            for alias in ("default", "core"):
                with connections[alias].cursor() as cursor:
                    cursor.execute("SELECT current_database()")
                    if cursor.fetchone()[0] != settings.DATABASES[alias]["NAME"]:
                        raise CommandError("Unexpected database connection.")
                    if alias == "core":
                        cursor.execute("SHOW transaction_read_only")
                        if cursor.fetchone()[0] != "on":
                            raise CommandError("Core connection is not read-only.")
                        for table in ("beneficiaries", "ngos", "digital_ids"):
                            cursor.execute("SELECT has_table_privilege(current_user, %s, 'SELECT'), "
                                           "has_table_privilege(current_user, %s, 'INSERT,UPDATE,DELETE,TRUNCATE,TRIGGER,REFERENCES')",
                                           ["public."+table, "public."+table])
                            readable, writable = cursor.fetchone()
                            if not readable or writable:
                                raise CommandError("Core role is missing SELECT or has excess privileges.")
                self.stdout.write(self.style.SUCCESS(alias + " PostgreSQL connection OK"))
            record = core.read_snapshot(options["identity"] or uuid4())
            if options["identity"] and not core.active_record(record):
                raise CommandError("Synthetic identity is missing or not eligible.")
            self.stdout.write(self.style.SUCCESS("Core schema query and read-only grants verified."))
        except (DatabaseError, core.CoreUnavailable) as exc:
            raise CommandError("Database connection or schema check failed; inspect configuration with the database owner.") from exc
