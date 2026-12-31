"""Shared registration and approval. Local development only until deployment hardening."""
from calendar import monthrange
from datetime import date, timedelta
from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
import uuid
from django.db import transaction, IntegrityError
from django.db.models import F
from django.utils import timezone
from rest_framework import serializers
from rest_framework.parsers import MultiPartParser, FormParser
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView
from .models import RegistrationApplication as Application, RegistrationDocument as Document, Beneficiary, EmailChallenge, MembershipExpiryChange, NgoAdministrator, NgoActivity, MobileSession
from .roles import mobile_role

REQUIRED = {
    "beneficiary": ("identity", "utility_bills", "photo"),
    "restaurant": ("identity", "registration"),
    "sponsor": ("identity",),
    "ngo": ("identity", "registration"),
    "pharmacy": ("identity", "license"),
    "lab": ("identity", "license"),
}
OPTIONAL = {"beneficiary": ("income_proof",)}
LABELS = {"identity":"CNIC (front and back in one file)", "utility_bills":"Last 3 months utility bills (one file)", "photo":"Applicant photograph (JPEG/PNG)", "income_proof":"Income proof (optional)", "registration":"Organization registration certificate", "license":"Professional or facility license"}
MAX_FILE = 5 * 1024 * 1024

class SignupInput(serializers.Serializer):
    role = serializers.ChoiceField(choices=list(REQUIRED))
    full_name = serializers.CharField(min_length=3,max_length=200)
    email = serializers.EmailField(max_length=150)
    password = serializers.CharField(min_length=10,max_length=128,write_only=True,trim_whitespace=False)
    phone = serializers.CharField(min_length=7,max_length=32)
    address = serializers.CharField(max_length=500)
    cnic = serializers.CharField(max_length=15,required=False,allow_blank=True)
    ngo_reference = serializers.UUIDField(required=False, allow_null=True)

def eligible_ngos(role=None):
    from django.db.models import Q
    today=timezone.localdate()
    qs=Application.objects.filter(role="ngo",status="approved",membership_restriction="active",membership_expires_on__gt=today).filter(Q(membership_plan="annual")|Q(membership_plan="trial",membership_started_on__gt=today-timedelta(days=5),membership_started_on__lte=today))
    if role=="beneficiary":
        qs=qs.filter(Q(membership_plan="annual")|Q(beneficiary_slots_used__lt=5))
    return qs.order_by("full_name","pk")

class SignupNgos(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    def get(self, request):
        if not settings.CAREGRID_INTEGRATED_ADMIN or settings.CAREGRID_SHARED_CORE:
            return Response({"detail":"Registration unavailable."}, status=503)
        return Response({"ngos":[{"id":str(n.pk),"name":n.full_name,"plan":n.membership_plan,"beneficiary_slots_left":n.beneficiary_slots_left} for n in eligible_ngos()]})

def read_document(kind, uploaded):
    if not uploaded or uploaded.size <= 0 or uploaded.size > MAX_FILE:
        raise serializers.ValidationError({kind:"Choose a file of 1 byte to 5 MB."})
    data = uploaded.read(MAX_FILE+1)
    if len(data) > MAX_FILE or len(data) != uploaded.size:
        raise serializers.ValidationError({kind:"Invalid file size."})
    if data.startswith(b"%PDF-"):
        mime, ext = "application/pdf", ".pdf"
    elif data.startswith(b"\xff\xd8\xff"):
        mime, ext = "image/jpeg", ".jpg"
    elif data.startswith(b"\x89PNG\r\n\x1a\n"):
        mime, ext = "image/png", ".png"
    else:
        raise serializers.ValidationError({kind:"Only PDF, JPEG and PNG files are accepted."})
    if kind == "photo" and mime == "application/pdf":
        raise serializers.ValidationError({kind:"Choose a JPEG or PNG photo."})
    # Do not trust original filenames, MIME metadata or paths.
    return {"kind":kind,"filename":kind+ext,"content_type":mime,"content":data}

def submit_application(data, uploads):
    if settings.CAREGRID_SHARED_CORE:
        raise serializers.ValidationError({"detail": "Central registration is not available yet."})
    form = SignupInput(data=data)
    form.is_valid(raise_exception=True)
    values = dict(form.validated_data)
    email = values.pop("email").lower()
    password = values.pop("password")
    role = values["role"]
    ngo_id = values.pop("ngo_reference", None)
    if role == "ngo" and ngo_id:
        raise serializers.ValidationError({"ngo_reference":"NGOs register with Membership Admin."})
    if role != "ngo" and not ngo_id:
        raise serializers.ValidationError({"ngo_reference":"Select a registered NGO."})
    if role == "beneficiary":
        import re
        raw = values.get("cnic","")
        if re.fullmatch(r"[0-9]{13}", raw):
            values["cnic"] = raw[:5]+"-"+raw[5:12]+"-"+raw[12:]
        if not re.fullmatch(r"[0-9]{5}-[0-9]{7}-[0-9]", values.get("cnic","")):
            raise serializers.ValidationError({"cnic":"Use CNIC format 12345-1234567-1."})
    required = REQUIRED[role]
    optional = OPTIONAL.get(role, ())
    if set(uploads) - set(required + optional):
        raise serializers.ValidationError({"documents":"Unexpected document field."})
    if hasattr(uploads, "getlist") and any(len(uploads.getlist(k)) != 1 for k in uploads):
        raise serializers.ValidationError({"documents":"Upload one file per field."})
    docs = [read_document(k, uploads.get(k)) for k in required]
    docs += [read_document(k, uploads[k]) for k in optional if k in uploads]
    users = get_user_model().objects
    candidate = get_user_model()(username=email,email=email,first_name=values["full_name"][:150])
    try:
        validate_password(password,candidate)
    except ValidationError as exc:
        raise serializers.ValidationError({"password":exc.messages})
    try:
        with transaction.atomic():
            if users.filter(email__iexact=email).exists() or users.filter(username__iexact=email).exists():
                raise serializers.ValidationError({"email":"Account unavailable. Sign in or contact support."})
            ngo = eligible_ngos(role).select_for_update().filter(pk=ngo_id).first() if ngo_id else None
            if role != "ngo" and not ngo:
                raise serializers.ValidationError({"ngo_reference":"Select an active NGO eligible for this account type."})
            user = users.create_user(username=email,email=email,password=password,first_name=values["full_name"][:150])
            app = Application.objects.create(user=user,requested_ngo=ngo,**values)
            Document.objects.bulk_create([Document(application=app,**d) for d in docs])
    except IntegrityError:
        raise serializers.ValidationError({"email":"Account unavailable. Sign in or contact support."})
    return app

@transaction.atomic
def submit_self_registration(data, uploads):
    """Only the public web and mobile forms use this entry point."""
    app = submit_application(data, uploads)
    from .account_security import consume_email_proof, record_email, SecurityError
    try:
        consume_email_proof(app.user.email, data.get("email_proof", ""))
    except SecurityError as exc:
        raise serializers.ValidationError({"email": str(exc)}) from exc
    record_email(app.user)
    if app.role == "sponsor":
        # Self-registration has no human reviewer. Keep the validated NGO link.
        app.status = "approved"
        app.save(update_fields=["status"])
        NgoActivity.objects.create(
            ngo=app.requested_ngo, actor=app.user,
            action="sponsor_self_registered", beneficiary_reference=str(app.pk),
        )
    return app

def membership_admin(user):
    return user.is_authenticated and user.is_active and user.is_staff and not user.is_superuser and user.groups.filter(name="CareGrid Membership Admin").exists()

def ngo_for_user(user):
    if not user.is_authenticated or not user.is_active or user.is_staff or user.is_superuser:
        return None
    link = NgoAdministrator.objects.select_related("ngo").filter(user=user).first()
    if link:
        return link.ngo
    return Application.objects.filter(user=user, role="ngo").first()

def provision_ngo_admin(ngo_id, reviewer, email, password, confirmation):
    if settings.CAREGRID_SHARED_CORE or not membership_admin(reviewer):
        raise PermissionError("Membership administrator required.")
    email = email.strip().lower()
    validate_email(email)
    if len(email)>150 or len(password)<10 or len(password)>128 or password != confirmation:
        raise ValidationError("Enter a valid email and matching passwords of 10–128 characters.")
    try:
        with transaction.atomic():
            ngo = Application.objects.select_for_update().get(pk=ngo_id,role="ngo",status="approved")
            if NgoAdministrator.objects.filter(ngo=ngo).exists():
                raise ValidationError("This NGO already has an administrator.")
            users=get_user_model().objects
            if users.filter(email__iexact=email).exists() or users.filter(username__iexact=email).exists():
                raise ValidationError("Choose a separate, unused administrator email.")
            candidate=get_user_model()(username=email,email=email)
            validate_password(password,candidate)
            user=users.create_user(username=email,email=email,password=password)
            link=NgoAdministrator.objects.create(ngo=ngo,user=user,created_by=reviewer)
            NgoActivity.objects.create(ngo=ngo,actor=reviewer,action="admin_created")
            return link
    except IntegrityError:
        raise ValidationError("An administrator or account already exists.")

def update_ngo_admin(ngo_id, reviewer, action, email="", password="", confirmation=""):
    if settings.CAREGRID_SHARED_CORE or not membership_admin(reviewer):
        raise PermissionError("Membership administrator required.")
    try:
        with transaction.atomic():
            ngo=Application.objects.select_for_update().get(pk=ngo_id,role="ngo",status="approved")
            link=NgoAdministrator.objects.select_for_update().filter(ngo=ngo).first()
            if not link:
                raise ValidationError("No administrator exists for this NGO.")
            user=get_user_model().objects.select_for_update().get(pk=link.user_id)
            if user.is_staff or user.is_superuser:
                raise PermissionError("Invalid administrator account.")
            if action=="remove":
                user.is_active=False
                user.set_unusable_password()
                user.save(update_fields=["is_active","password"])
                link.delete()
            elif action=="credentials":
                email=email.strip().lower()
                validate_email(email)
                if len(email)>150:
                    raise ValidationError("Email is too long.")
                users=get_user_model().objects.exclude(pk=user.pk)
                if users.filter(email__iexact=email).exists() or users.filter(username__iexact=email).exists():
                    raise ValidationError("This email is already in use.")
                from .account_security import profile
                security = profile(user)
                if email != user.email.lower() and security and security.verified_at:
                    raise ValidationError("The administrator must verify a new address in their Security Preferences.")
                user.email=email
                user.username=email
                if password or confirmation:
                    if password!=confirmation or not 10<=len(password)<=128:
                        raise ValidationError("Enter matching passwords of 10–128 characters.")
                    validate_password(password,user)
                    user.set_password(password)
                user.save(update_fields=["email","username","password"])
            else:
                raise ValidationError("Unknown administrator action.")
            EmailChallenge.objects.filter(user=user,consumed=False).update(consumed=True)
            MobileSession.objects.filter(user=user).delete()
            ngo.membership_access_version+=1
            ngo.save(update_fields=["membership_access_version"])
            NgoActivity.objects.create(ngo=ngo,actor=reviewer,action="admin_removed" if action=="remove" else "admin_credentials_changed")
    except IntegrityError:
        raise ValidationError("This email is already in use.")

def can_review(user, app):
    if app.role == "ngo":
        return membership_admin(user)
    if not app.requested_ngo_id:
        return False
    ngo = ngo_for_user(user)
    return bool(ngo and ngo.pk == app.requested_ngo_id and ngo.full_access
        and NgoAdministrator.objects.filter(ngo=ngo,user=user).exists())

def add_months(day, months):
    year, month = divmod(day.year * 12 + day.month - 1 + months, 12)
    return day.replace(year=year, month=month+1, day=min(day.day, monthrange(year, month+1)[1]))

def attach_beneficiary(app, ngo_reference):
    """Must run in the caller's atomic transaction; quota is cumulative, not reset by blocking."""
    try:
        ngo = Application.objects.select_for_update().get(pk=ngo_reference, role="ngo", status="approved")
    except (Application.DoesNotExist, ValidationError, ValueError):
        raise ValidationError("Select an approved NGO from the registry.")
    if not ngo.full_access:
        raise ValidationError("The selected NGO membership is inactive.")
    eligible = Application.objects.filter(pk=ngo.pk, status="approved", membership_restriction="active", membership_expires_on__gt=timezone.localdate())
    if ngo.membership_plan == "trial":
        eligible = eligible.filter(membership_plan="trial", beneficiary_slots_used__lt=5)
    else:
        eligible = eligible.filter(membership_plan="annual")
    if eligible.update(beneficiary_slots_used=F("beneficiary_slots_used")+1) != 1:
        raise ValidationError("Trial limit reached (5 beneficiaries), or membership changed. Activate an annual license to continue.")
    return Beneficiary.objects.create(user=app.user,full_name=app.full_name,cnic=app.cnic,
        phone=app.phone,address=app.address,ngo_name=ngo.full_name,ngo_reference=str(ngo.pk),account_status="active")

def register_ngo_beneficiary(ngo_id, user, data, uploads):
    if settings.CAREGRID_SHARED_CORE:
        raise PermissionError("Local registration only.")
    with transaction.atomic():
        ngo = Application.objects.select_for_update().get(pk=ngo_id,role="ngo",status="approved")
        if not user.is_active or user.is_staff or user.is_superuser or not (ngo.user_id==user.pk or NgoAdministrator.objects.filter(ngo=ngo,user=user).exists()):
            raise PermissionError("NGO access required.")
        if not ngo.full_access:
            raise ValidationError("Your NGO membership is inactive.")
        if ngo.membership_plan == "trial" and ngo.beneficiary_slots_used >= 5:
            raise ValidationError("Trial limit reached (5 beneficiaries). Activate an annual license to continue.")
        payload = data.copy()
        payload["role"] = "beneficiary"
        payload["ngo_reference"] = str(ngo.pk)
        if payload.get("password") != payload.get("confirm_password"):
            raise ValidationError("Passwords do not match.")
        app = submit_application(payload,uploads)
        attach_beneficiary(app, str(ngo.pk))
        app.status = "approved"
        app.reviewed_by = user
        app.reviewed_at = timezone.now()
        app.save(update_fields=["status","reviewed_by","reviewed_at"])
        NgoActivity.objects.create(ngo=ngo,actor=user,action="beneficiary_registered",beneficiary_reference=str(app.pk))
        return app

def ngo_card_prefix(name):
    """Readable two-letter issuer prefix; UUID suffix supplies global uniqueness."""
    import re
    import unicodedata
    words = re.findall(r"[A-Z]+", unicodedata.normalize("NFKD",name).encode("ascii","ignore").decode("ascii").upper())
    # Treat common organization descriptors as suffixes, not initials.
    words = [word for word in words if word not in {"FOUNDATION","WELFARE","TRUST","SOCIETY","ORGANIZATION","NGO","PAKISTAN","CHARITY"}]
    if not words:
        return "NG"
    if words[0].startswith("ALKHIDMAT"):
        return "AK"
    if len(words)>1:
        return words[0][0]+words[1][0]
    return (words[0]+"G")[:2]

def manage_ngo_beneficiary(ngo_id,user,pk,action,access_version):
    if settings.CAREGRID_SHARED_CORE:
        raise PermissionError("Local registration only.")
    with transaction.atomic():
        ngo=Application.objects.select_for_update().get(pk=ngo_id,role="ngo",status="approved")
        if not ngo.full_access or ngo.membership_access_version!=access_version or not user.is_active or user.is_staff or user.is_superuser or not NgoAdministrator.objects.filter(ngo=ngo,user=user).exists():
            raise PermissionError("Full-access NGO administrator required.")
        p=Beneficiary.objects.select_for_update().filter(pk=pk,ngo_reference=str(ngo.pk)).first()
        if not p:
            raise Beneficiary.DoesNotExist()
        today=timezone.localdate()
        if action=="block_account" and p.account_status=="active":
            p.account_status="blocked"
            MobileSession.objects.filter(user=p.user).delete()
            EmailChallenge.objects.filter(user=p.user,consumed=False).update(consumed=True)
        elif action=="reactivate_account" and p.account_status=="blocked":
            p.account_status="active"
        elif action=="issue_card" and not p.digital_id and p.account_status=="active":
            p.digital_id=ngo_card_prefix(ngo.full_name)+"-"+uuid.uuid4().hex.upper()
            p.card_status="active"
            p.issued_at=today
            p.expires_at=add_months(today,12)
        elif action=="block_card" and p.digital_id and p.card_status=="active":
            p.card_status="blocked"
        elif action=="reactivate_card" and p.digital_id and p.card_status=="blocked" and p.expires_at and p.expires_at>=today and p.account_status=="active":
            p.card_status="active"
        else:
            raise ValidationError("This action is unavailable for the current account or card state.")
        p.save()
        NgoActivity.objects.create(ngo=ngo,actor=user,action=action,beneficiary_reference=str(p.pk))

def decide(app_id, reviewer, action, reason="", ngo_name="", ngo_reference=""):
    if settings.CAREGRID_SHARED_CORE:
        raise ValidationError("Central approval must be performed by the authoritative service.")
    if action not in ("approve","reject") or (action=="reject" and not reason.strip()):
        raise ValidationError("Select approval or provide a rejection reason.")
    with transaction.atomic():
        app = Application.objects.select_for_update().select_related("user").get(pk=app_id)
        if not can_review(reviewer, app):
            raise PermissionError("Reviewer is not authorized for this application.")
        if app.status != "pending":
            raise ValidationError("This application has already been reviewed.")
        if app.user.is_staff or app.user.is_superuser or not app.user.is_active:
            raise ValidationError("Invalid applicant account.")
        if app.role != "ngo":
            ngo = Application.objects.select_for_update().get(pk=app.requested_ngo_id)
            if not ngo.full_access:
                raise PermissionError("Active eligible NGO membership required.")
            if ngo_reference and ngo_reference != str(ngo.pk):
                raise ValidationError("The applicant's selected NGO cannot be changed during review.")
            if action=="approve" and app.role=="beneficiary":
                attach_beneficiary(app, str(ngo.pk))
            NgoActivity.objects.create(ngo=ngo,actor=reviewer,action="application_"+action,beneficiary_reference=str(app.pk))
        app.status = "approved" if action=="approve" else "rejected"
        app.reviewed_by = reviewer
        app.reviewed_at = timezone.now()
        app.decision_reason = reason.strip()[:500]
        fields = ["status","reviewed_by","reviewed_at","decision_reason"]
        if action == "approve" and app.role == "ngo":
            app.membership_started_on = timezone.localdate()
            app.membership_expires_on = add_months(app.membership_started_on,1)
            fields += ["membership_started_on", "membership_expires_on"]
        app.save(update_fields=fields)
    return app

def change_membership(app_id, reviewer, action, expires_on="", reason=""):
    if settings.CAREGRID_SHARED_CORE or not membership_admin(reviewer):
        raise PermissionError("Membership administrator required.")
    with transaction.atomic():
        app = Application.objects.select_for_update().get(pk=app_id, role="ngo")
        if app.status != "approved":
            raise ValidationError("Approve this NGO before managing its membership.")
        today = timezone.localdate()
        if action in ("suspend", "block"):
            target = "suspended" if action == "suspend" else "blocked"
            if app.membership_restriction == target:
                raise ValidationError("This restriction is already active.")
            app.membership_restriction = target
            app.membership_access_version += 1
            EmailChallenge.objects.filter(user_id__in=[app.user_id]+list(NgoAdministrator.objects.filter(ngo=app).values_list('user_id',flat=True)), consumed=False).update(consumed=True)
            app.save(update_fields=["membership_restriction","membership_access_version"])
        elif action == "reactivate" and app.membership_restriction != "active":
            app.membership_restriction = "active"
            app.save(update_fields=["membership_restriction"])
        elif action == "edit_expiry":
            try:
                new_date = date.fromisoformat(expires_on)
                if new_date.isoformat() != expires_on:
                    raise ValueError()
            except (TypeError, ValueError):
                raise ValidationError("Choose a valid expiry date.")
            reason = reason.strip()
            if not reason or len(reason) > 500:
                raise ValidationError("Enter a reason of 1–500 characters for the expiry change.")
            if app.membership_started_on and new_date < app.membership_started_on:
                raise ValidationError("Expiry cannot precede the membership start date.")
            if app.membership_plan == "trial" and (not app.trial_expiry_cap or new_date > app.trial_expiry_cap):
                raise ValidationError("A free trial cannot exceed one calendar month from its original start date.")
            old_date = app.membership_expires_on
            if old_date == new_date:
                raise ValidationError("Select a different expiry date.")
            app.membership_expires_on = new_date
            fields = ["membership_expires_on"]
            if new_date <= today:
                app.membership_access_version += 1
                fields.append("membership_access_version")
                EmailChallenge.objects.filter(user_id__in=[app.user_id]+list(NgoAdministrator.objects.filter(ngo=app).values_list('user_id',flat=True)), consumed=False).update(consumed=True)
            app.save(update_fields=fields)
            MembershipExpiryChange.objects.create(application=app, changed_by=reviewer, old_expiry=old_date, new_expiry=new_date, reason=reason)
        elif action == "renew":
            app.membership_started_on = app.membership_started_on or today
            app.membership_expires_on = add_months(max(today, app.membership_expires_on or today), 12)
            app.membership_plan = "annual"
            app.save(update_fields=["membership_started_on","membership_expires_on","membership_plan"])
        else:
            raise ValidationError("This membership action is not available.")
    return app

class Signup(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    parser_classes = [MultiPartParser,FormParser]
    throttle_scope = "mobile_signup"
    def post(self,request):
        if not settings.CAREGRID_INTEGRATED_ADMIN:
            return Response({"detail":"Registration is not enabled for this deployment."},status=503)
        app = submit_self_registration(request.data, request.FILES)
        return Response({"reference":str(app.pk),"status":app.status},status=201)
