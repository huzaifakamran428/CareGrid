import secrets
from datetime import timedelta
from django.contrib.auth import authenticate, get_user_model
from django.contrib.auth.hashers import make_password, check_password
from django.core.mail import send_mail
from django.db import transaction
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
from rest_framework.exceptions import PermissionDenied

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
        from .demo_login import seconds_left
        if user is None and getattr(settings, "CAREGRID_PORTAL_POSTGRES", False):
            candidate = get_user_model().objects.filter(username="ahmad", email__iexact=email).first()
            if candidate and seconds_left(candidate) and get_user_model().objects.filter(email__iexact=email).count() == 1:
                user = authenticate(request, username=candidate.username, password=form.validated_data["password"])
                if not user or user.pk != candidate.pk:
                    return invalid_login()
        if not allowed(user) or user.email.lower() != email:
            return invalid_login()
        now = timezone.now()
        code = f"{secrets.randbelow(1000000):06d}"
        with transaction.atomic():
            user = get_user_model().objects.select_for_update().get(pk=user.pk)
            if not allowed(user):
                return invalid_login()
            duration = seconds_left(user)
            if duration and mobile_role(user) == "beneficiary":
                EmailChallenge.objects.filter(user=user, consumed=False).update(consumed=True)
                token = secrets.token_urlsafe(32)
                MobileSession.objects.filter(user=user, expires_at__lte=now).delete()
                MobileSession.objects.create(user=user, token_hash=token_hash(token),
                                             expires_at=now+timedelta(seconds=duration))
                response = Response({"token": token, "expires_in": duration, "role": "beneficiary"})
                response["Cache-Control"] = "no-store"
                return response
            if EmailChallenge.objects.filter(user=user, created_at__gt=now-timedelta(seconds=60)).exists():
                return Response({"detail": "Please wait before requesting another code."}, status=429)
            EmailChallenge.objects.filter(user=user, consumed=False).update(consumed=True)
            challenge = EmailChallenge.objects.create(user=user, code_hash=make_password(code),
                expires_at=now+timedelta(minutes=5))
        try:
            send_mail("CareGrid sign-in code", f"Your CareGrid sign-in code is {code}. It expires in 5 minutes. Do not share it.",
                      None, [user.email], fail_silently=False)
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
        return Response({"digital_id": p.digital_id, "status": card_status,
                         "full_name": p.full_name, "cnic": p.cnic, "address": p.address,
                         "ngo_name": p.ngo_name, "issued_at": p.issued_at, "expires_at": p.expires_at,
                         "updated_at": p.updated_at.isoformat()})
