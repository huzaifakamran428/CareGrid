import hashlib
from django.utils import timezone
from rest_framework.authentication import BaseAuthentication, get_authorization_header
from rest_framework.exceptions import AuthenticationFailed
from .models import Beneficiary, MobileSession

def token_hash(token):
    return hashlib.sha256(token.encode("ascii")).hexdigest()

class MobileAuthentication(BaseAuthentication):
    def authenticate_header(self, request):
        return "Bearer"

    def authenticate(self, request):
        parts = get_authorization_header(request).split()
        if not parts:
            return None
        if len(parts) != 2 or parts[0].lower() != b"bearer":
            raise AuthenticationFailed("Invalid session.")
        try:
            digest = token_hash(parts[1].decode("ascii"))
        except (UnicodeError, ValueError):
            raise AuthenticationFailed("Invalid session.")
        session = MobileSession.objects.select_related("user").filter(
            token_hash=digest, expires_at__gt=timezone.now()).first()
        if not session or not session.user.is_active or session.user.is_staff or session.user.is_superuser:
            raise AuthenticationFailed("Session expired or unavailable.")
        if not Beneficiary.objects.filter(user=session.user, account_status="active").exists():
            session.delete()
            raise AuthenticationFailed("Account access restricted.")
        return session.user, session
