from django.conf import settings
from datetime import timedelta
from django.utils import timezone
from django.contrib.auth import get_user_model
from django.core import signing
from rest_framework.authentication import BaseAuthentication, get_authorization_header
from rest_framework.exceptions import AuthenticationFailed, PermissionDenied

class SignedAuthentication(BaseAuthentication):
    def authenticate_header(self, request):
        return 'Bearer'
    def authenticate(self, request):
        parts = get_authorization_header(request).split()
        if not parts:
            return None
        if len(parts) != 2 or parts[0].lower() != b'bearer':
            raise AuthenticationFailed('Invalid authorization header')
        from services.auth_service.apps.accounts.models.user import LoginToken
        try:
            data = signing.loads(parts[1].decode(), salt='caregrid-api', max_age=3600)
            token = LoginToken.objects.using('identity').select_related('user').get(pk=data['token'])
            if not token.user.is_active or timezone.now() >= token.created_at + timedelta(hours=1):
                raise ValueError()
            return token.user, token
        except (signing.BadSignature, ValueError, TypeError, KeyError, UnicodeError, LoginToken.DoesNotExist):
            raise AuthenticationFailed('Invalid or revoked token')

def require_role(request, *roles):
    if request.user.role not in roles:
        raise PermissionDenied('Role not permitted')

def tenant(request):
    require_role(request, 'ngo')
    from services.organization_service.apps.ngos.models import NGOMembership
    memberships = NGOMembership.objects.filter(user_reference_id=request.user.pk, status='active', ngo__status='active')
    selected = request.headers.get('X-NGO-ID')
    if selected:
        memberships = memberships.filter(ngo_id=selected)
    if memberships.count() != 1:
        raise PermissionDenied('Select an authorized active NGO')
    return memberships.get().ngo

from drf_spectacular.extensions import OpenApiAuthenticationExtension
class SignedAuthenticationSchema(OpenApiAuthenticationExtension):
    target_class = SignedAuthentication
    name = 'bearerAuth'
    def get_security_definition(self, auto_schema):
        return {'type':'http','scheme':'bearer'}
