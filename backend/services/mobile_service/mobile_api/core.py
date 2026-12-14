"""Read-only adapter to S2-03. Core schema is owned by the database team."""
from django.db import connections, DatabaseError
from django.utils import timezone
from rest_framework.exceptions import APIException, PermissionDenied

class CoreUnavailable(APIException):
    status_code = 503
    default_detail = "CareGrid records are temporarily unavailable."
    default_code = "core_unavailable"

class CoreReadOnlyRouter:
    def allow_migrate(self, db, app_label, model_name=None, **hints):
        return False if db == "core" else None

def read_snapshot(identity_uuid):
    sql = """
        SELECT b.id, b.full_name, b.cnic, b.phone, b.address,
               b.account_status, n.id AS ngo_reference, n.name AS ngo_name,
               n.status AS ngo_status, d.unique_code AS digital_id,
               d.card_status, d.issued_at, d.expires_at, d.updated_at
        FROM public.beneficiaries b
        LEFT JOIN public.ngos n ON n.id = b.ngo_id
        LEFT JOIN LATERAL (
            SELECT unique_code, card_status, issued_at, expires_at, updated_at
            FROM public.digital_ids WHERE beneficiary_id = b.id
            ORDER BY (card_status = 'active') DESC, issued_at DESC, id DESC LIMIT 1
        ) d ON TRUE
        WHERE b.user_reference_id = %s::uuid
    """
    try:
        with connections["core"].cursor() as cursor:
            cursor.execute(sql, [str(identity_uuid)])
            row = cursor.fetchone()
            return dict(zip([c[0] for c in cursor.description], row)) if row else None
    except DatabaseError as exc:
        raise CoreUnavailable() from exc

def active_record(record):
    return bool(record and record["account_status"] == "active" and
                record["ngo_reference"] and record["ngo_status"] == "active")

def linked_snapshot(user):
    from .models import CoreIdentityLink
    if not user or not user.is_active or user.is_staff or user.is_superuser:
        return None
    identity = CoreIdentityLink.objects.filter(user=user).values_list("identity_uuid", flat=True).first()
    return read_snapshot(identity) if identity else None

def require_snapshot(user):
    record = linked_snapshot(user)
    if not active_record(record):
        raise PermissionDenied("Beneficiary account access restricted.")
    return record

def profile_payload(record, email):
    return {"role": "beneficiary", "full_name": record["full_name"], "email": email,
            "cnic": record["cnic"] or "", "phone": record["phone"] or "",
            "address": record["address"], "ngo_name": record["ngo_name"],
            "ngo_reference": str(record["ngo_reference"]), "account_status": "active", "updated_at": None}

def card_payload(record):
    state = record["card_status"] or "not_issued"
    if not record["digital_id"] or not record["issued_at"]:
        state = "not_issued"
    elif state == "active" and record["expires_at"] and record["expires_at"] <= timezone.now():
        state = "expired"
    elif state not in ("active", "blocked", "expired", "revoked"):
        state = "not_issued"
    return {"digital_id": record["digital_id"], "status": state,
            "full_name": record["full_name"], "cnic": record["cnic"] or "",
            "address": record["address"], "ngo_name": record["ngo_name"],
            "issued_at": record["issued_at"], "expires_at": record["expires_at"], "updated_at": record["updated_at"]}
