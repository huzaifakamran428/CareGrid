"""Public mailbox-ownership proof and password recovery API; never issue an account session here."""
from django.conf import settings
from rest_framework import serializers
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView
from .account_security import issue_email_proof, verify_email_proof, SecurityError

class EmailProofRequest(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_scope = "email_proof"
    def post(self, request):
        if not settings.CAREGRID_INTEGRATED_ADMIN:
            return Response({"detail":"Registration unavailable."},status=503)
        try:
            challenge = issue_email_proof(request.data.get("email",""))
        except SecurityError as exc:
            return Response({"detail":str(exc)},status=exc.status)
        return Response({"challenge_id":str(challenge.pk),"expires_in":600})


class EmailProofVerify(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_scope = "email_proof_verify"
    def post(self, request):
        if not settings.CAREGRID_INTEGRATED_ADMIN:
            return Response({"detail":"Registration unavailable."},status=503)
        try:
            proof = verify_email_proof(request.data.get("challenge_id"),request.data.get("code",""))
        except SecurityError as exc:
            return Response({"detail":str(exc)},status=exc.status)
        return Response({"email_proof":proof})


class PasswordResetRequest(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_scope = "password_recovery"
    def post(self, request):
        from .password_recovery import send_reset
        if not settings.CAREGRID_INTEGRATED_ADMIN:
            return Response({"detail":"Password recovery unavailable."},status=503)
        try:
            send_reset(request.data.get("email",""))
        except SecurityError as exc:
            return Response({"detail":str(exc)},status=exc.status)
        return Response({"detail":"If an eligible account exists, a reset link will be sent."})


class GoogleAvailability(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    def get(self,request):
        from .security_portal import google_configured
        return Response({"enabled":bool(settings.CAREGRID_INTEGRATED_ADMIN and google_configured())})


class MobileGoogleStart(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_scope = "google_start"
    def post(self,request):
        import secrets
        from datetime import timedelta
        from django.urls import reverse
        from django.utils import timezone
        from .models import MobileGoogleFlow
        from .security_portal import google_configured
        from .password_recovery import origin
        from .account_security import digest
        if not settings.CAREGRID_INTEGRATED_ADMIN or not google_configured():
            return Response({"detail":"Google sign-in is not configured."},status=503)
        secret=secrets.token_urlsafe(32)
        flow=MobileGoogleFlow.objects.create(poll_hash=digest(secret,"google-poll"),
                                            expires_at=timezone.now()+timedelta(minutes=5))
        return Response({"id":str(flow.pk),"poll_secret":secret,"expires_in":300,
                         "url":origin()+reverse("google_mobile_browser",args=[flow.pk])})


class MobileGooglePoll(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_scope = "google_poll"
    def post(self,request):
        from uuid import UUID
        from django.db import transaction
        from django.utils import timezone
        from django.utils.crypto import constant_time_compare
        from .models import MobileGoogleFlow
        from .account_security import digest
        if not settings.CAREGRID_INTEGRATED_ADMIN:
            return Response({"detail":"Google sign-in unavailable."},status=503)
        try:
            pk=UUID(str(request.data.get("id","")))
            secret=str(request.data.get("poll_secret",""))
            if len(secret)>100:
                raise ValueError
        except (ValueError,TypeError):
            return Response({"detail":"Invalid mobile sign-in."},status=401)
        with transaction.atomic():
            flow=MobileGoogleFlow.objects.select_for_update().filter(pk=pk,consumed=False,
                                            expires_at__gt=timezone.now()).first()
            if not flow or not constant_time_compare(flow.poll_hash,digest(secret,"google-poll")):
                return Response({"detail":"Invalid or expired mobile sign-in."},status=401)
            if not flow.challenge_id:
                return Response({"status":"pending"})
            challenge=flow.challenge
            if challenge.expires_at<=timezone.now() or challenge.consumed:
                return Response({"detail":"Invalid or expired mobile sign-in."},status=401)
            # Poll proof remains private. Consume the handoff exactly once; then normal MFA applies.
            flow.consumed=True
            flow.save(update_fields=["consumed"])
            return Response({"status":"ready","challenge_id":str(challenge.pk),"method":challenge.method})
