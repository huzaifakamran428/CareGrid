import secrets
from datetime import timedelta
from django.contrib.auth import authenticate, get_user_model
from django.contrib.auth.hashers import make_password, check_password
from .email_delivery import account_greeting_name, send_verification_code
from django.db import transaction
from django.core.exceptions import ValidationError
from django.http import HttpResponse
from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache
from django.utils import timezone
from rest_framework import serializers, status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView
from .authentication import token_hash
from .models import Beneficiary, EmailChallenge, MobileSession, RegistrationApplication
from .roles import mobile_role
from django.conf import settings
from . import core
from rest_framework.exceptions import NotFound, PermissionDenied

class LoginInput(serializers.Serializer):
    email = serializers.EmailField(max_length=150)
    password = serializers.CharField(max_length=256, trim_whitespace=False, write_only=True)

class VerifyInput(serializers.Serializer):
    challenge_id = serializers.UUIDField()
    code = serializers.RegexField(r"^[0-9]{6}$")

def allowed(user):
    return mobile_role(user) is not None

def invalid_login():
    return Response({"detail": "Invalid credentials or account access restricted."}, status=401)

class Login(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_scope = "mobile_login"

    def post(self, request):
        form = LoginInput(data=request.data)
        form.is_valid(raise_exception=True)
        email = form.validated_data["email"].strip().lower()
        user = authenticate(request, username=email, password=form.validated_data["password"])
        if not allowed(user) or user.email.lower() != email:
            return invalid_login()
        now = timezone.now()
        code = f"{secrets.randbelow(1000000):06d}"
        with transaction.atomic():
            user = get_user_model().objects.select_for_update().get(pk=user.pk)
            if not allowed(user):
                return invalid_login()
            if EmailChallenge.objects.filter(user=user, created_at__gt=now-timedelta(seconds=60)).exists():
                return Response({"detail": "Please wait before requesting another code."}, status=429)
            EmailChallenge.objects.filter(user=user, consumed=False).update(consumed=True)
            challenge = EmailChallenge.objects.create(user=user, code_hash=make_password(code),
                expires_at=now+timedelta(minutes=5))
        try:
            send_verification_code(user.email, code, account_greeting_name(user))
        except Exception:
            EmailChallenge.objects.filter(pk=challenge.pk).update(consumed=True)
            return Response({"detail": "Email delivery unavailable. Try again later."}, status=503)
        return Response({"challenge_id": str(challenge.pk), "expires_in": 300})

class Verify(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_scope = "mobile_verify"

    def post(self, request):
        form = VerifyInput(data=request.data)
        form.is_valid(raise_exception=True)
        now = timezone.now()
        with transaction.atomic():
            challenge = EmailChallenge.objects.select_for_update().filter(pk=form.validated_data["challenge_id"]).first()
            if not challenge or challenge.consumed or challenge.expires_at <= now or challenge.attempts >= 5:
                return Response({"detail": "Invalid or expired code."}, status=401)
            challenge.attempts += 1
            valid = check_password(form.validated_data["code"], challenge.code_hash)
            if valid or challenge.attempts >= 5:
                challenge.consumed = True
            challenge.save(update_fields=["attempts", "consumed"])
            role = mobile_role(challenge.user) if valid else None
            if not valid or not role:
                return Response({"detail": "Invalid or expired code."}, status=401)
            token = secrets.token_urlsafe(32)
            MobileSession.objects.filter(user=challenge.user, expires_at__lte=now).delete()
            MobileSession.objects.create(user=challenge.user, token_hash=token_hash(token),
                                         expires_at=now+timedelta(hours=12))
        return Response({"token": token, "expires_in": 43200, "role": role})

class Logout(APIView):
    def post(self, request):
        request.auth.delete()
        return Response(status=204)

def current_profile(request):
    if mobile_role(request.user) != "beneficiary":
        raise PermissionDenied("Beneficiary role required.")
    return Beneficiary.objects.get(user=request.user)

class Profile(APIView):
    def get(self, request):
        if settings.CAREGRID_SHARED_CORE:
            return Response(core.profile_payload(core.require_snapshot(request.user), request.user.email))
        role = mobile_role(request.user)
        if role in ("restaurant","sponsor"):
            app = RegistrationApplication.objects.get(user=request.user)
            return Response({"role":role,"full_name":app.full_name,"email":request.user.email,
                "phone":app.phone,"address":app.address,"account_status":"active","application_status":app.status})
        p = current_profile(request)
        from .dashboard import overview
        return Response({"dashboard": overview(p), "full_name": p.full_name, "email": request.user.email,
                         "cnic": p.cnic, "phone": p.phone, "address": p.address,
                         "ngo_name": p.ngo_name, "ngo_reference": p.ngo_reference,
                         "account_status": p.account_status, "role": "beneficiary",
                         "updated_at": p.updated_at.isoformat()})

class AccountStatus(APIView):
    def get(self, request):
        if settings.CAREGRID_SHARED_CORE:
            core.require_snapshot(request.user)
            return Response({"role": "beneficiary", "account_status": "active", "updated_at": None})
        role = mobile_role(request.user)
        if role in ("restaurant","sponsor"):
            return Response({"role":role,"account_status":"active"})
        p = current_profile(request)
        return Response({"account_status": p.account_status, "role": "beneficiary",
                         "updated_at": p.updated_at.isoformat()})

class DigitalID(APIView):
    def get(self, request):
        if settings.CAREGRID_SHARED_CORE:
            return Response(core.card_payload(core.require_snapshot(request.user)))
        p = current_profile(request)
        card_status = p.card_status
        if not p.digital_id or not p.issued_at:
            card_status = "not_issued"
        elif card_status == "active" and p.expires_at and p.expires_at < timezone.localdate():
            card_status = "expired"
        from .subsidy_portal import attach_card_subsidies
        from .workflow_common import context
        subsidy = None
        try:
            ctx = context(request.user)
        except PermissionDenied:
            pass  # Legacy or unavailable NGO: never advertise an active entitlement.
        else:
            if ctx.role == "beneficiary":
                subsidy = attach_card_subsidies(ctx.ngo, [p])[0].subsidy
        return Response({"digital_id": p.digital_id, "status": card_status,
                         "full_name": p.full_name, "cnic": p.cnic, "address": p.address,
                         "ngo_name": p.ngo_name, "issued_at": p.issued_at, "expires_at": p.expires_at,
                         "updated_at": p.updated_at.isoformat(), "subsidy": subsidy})


@method_decorator(never_cache, name="dispatch")
class DigitalIDPhoto(APIView):
    """Return only the authenticated beneficiary's current card photograph.

    Use a small, normalized JPEG, never an original registration document,
    arbitrary record ID, public URL or persistent client-side photo storage.
    A missing or inactive card is not a session failure.
    """

    def get(self, request):
        from .eligibility import today
        from .photos import current_photo, normalize_photo
        from .workflow_common import context

        if settings.CAREGRID_SHARED_CORE:
            core.require_snapshot(request.user)
            raise NotFound("No card photograph available.")
        person = current_profile(request)
        if not (person.digital_id and person.digital_id.strip()
                and person.card_status == "active" and person.issued_at
                and person.expires_at and person.issued_at <= today() <= person.expires_at):
            raise NotFound("No card photograph available.")
        try:
            ctx = context(request.user)
        except PermissionDenied:
            # Legacy local records without an approved tenant have no photo route.
            raise NotFound("No card photograph available.")
        if ctx.role != "beneficiary" or str(ctx.ngo.pk) != person.ngo_reference:
            raise PermissionDenied("Beneficiary role required.")
        try:
            photo = current_photo(person, ctx.ngo)
            if photo:
                photo = normalize_photo(photo, thumbnail_size=(192, 256))
        except ValidationError:
            photo = None
        if not photo:
            raise NotFound("No card photograph available.")
        response = HttpResponse(photo, content_type="image/jpeg")
        response["Content-Disposition"] = 'inline; filename="digital-id-photo.jpg"'
        response["X-Content-Type-Options"] = "nosniff"
        response["Content-Security-Policy"] = "default-src 'none'; sandbox"
        response["Cross-Origin-Resource-Policy"] = "same-origin"
        return response
