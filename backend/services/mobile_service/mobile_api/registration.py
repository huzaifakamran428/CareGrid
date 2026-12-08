"""Shared registration and approval. Local development only until deployment hardening."""
from pathlib import PurePath
from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.db import transaction, IntegrityError
from django.utils import timezone
from rest_framework import serializers
from rest_framework.parsers import MultiPartParser, FormParser
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView
from .models import RegistrationApplication as Application, RegistrationDocument as Document, Beneficiary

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
    form = SignupInput(data=data)
    form.is_valid(raise_exception=True)
    values = dict(form.validated_data)
    email = values.pop("email").lower()
    password = values.pop("password")
    role = values["role"]
    if role == "beneficiary":
        import re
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
            user = users.create_user(username=email,email=email,password=password,first_name=values["full_name"][:150])
            app = Application.objects.create(user=user,**values)
            Document.objects.bulk_create([Document(application=app,**d) for d in docs])
    except IntegrityError:
        raise serializers.ValidationError({"email":"Account unavailable. Sign in or contact support."})
    return app

def mobile_role(user):
    if not user or not user.is_active or user.is_staff or user.is_superuser:
        return None
    if Beneficiary.objects.filter(user=user,account_status="active").exists():
        return "beneficiary"
    return Application.objects.filter(user=user,status="approved",role__in=["restaurant","sponsor"]).values_list("role",flat=True).first()

def decide(app_id, reviewer, action, reason="", ngo_name="", ngo_reference=""):
    if not reviewer.is_active or not reviewer.is_superuser or not reviewer.is_staff:
        raise PermissionError("System administrator required.")
    if action not in ("approve","reject") or (action=="reject" and not reason.strip()):
        raise ValidationError("Select approval or provide a rejection reason.")
    with transaction.atomic():
        app = Application.objects.select_for_update().select_related("user").get(pk=app_id)
        if app.status != "pending":
            raise ValidationError("This application has already been reviewed.")
        if app.user.is_staff or app.user.is_superuser or not app.user.is_active:
            raise ValidationError("Invalid applicant account.")
        if action=="approve" and app.role=="beneficiary":
            if not ngo_name.strip() or not ngo_reference.strip():
                raise ValidationError("Enter the assigned NGO name and reference.")
            Beneficiary.objects.create(user=app.user,full_name=app.full_name,cnic=app.cnic,
                phone=app.phone,address=app.address,ngo_name=ngo_name.strip()[:200],
                ngo_reference=ngo_reference.strip()[:80],account_status="active")
        app.status = "approved" if action=="approve" else "rejected"
        app.reviewed_by = reviewer
        app.reviewed_at = timezone.now()
        app.decision_reason = reason.strip()[:500]
        app.save(update_fields=["status","reviewed_by","reviewed_at","decision_reason"])
    return app

class Signup(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    parser_classes = [MultiPartParser,FormParser]
    throttle_scope = "mobile_signup"
    def post(self,request):
        if not settings.CAREGRID_INTEGRATED_ADMIN:
            return Response({"detail":"Registration is not enabled for this deployment."},status=503)
        app = submit_application(request.data,request.FILES)
        return Response({"reference":str(app.pk),"status":app.status},status=201)
