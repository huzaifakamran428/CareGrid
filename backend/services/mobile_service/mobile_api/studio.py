"""Role-specific previews. Only the fictional campaign review state is shared."""
from django.conf import settings
from django.db import transaction
from django.http import HttpResponseForbidden
from django.shortcuts import redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.decorators.http import require_GET
from rest_framework.authentication import SessionAuthentication
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView
from .authentication import MobileAuthentication
from .models import NgoActivity, RegistrationApplication, MobileSession
from .roles import studio_identity

LINKS = {
    'ngo-admin': ('/studio/', 'AI Studio'),
    'ngo': ('/campaign/', 'Campaign draft'),
    'pharmacy': ('/prescription-reader/', 'Prescription OCR'),
}

def access(request):
    if not settings.CAREGRID_INTEGRATED_ADMIN or not request.user.is_authenticated:
        return None, None
    role, ngo = studio_identity(request.user)
    if role in ('ngo','ngo-admin') and not isinstance(getattr(request,'auth',None), MobileSession):
        if request.session.get('cg_membership_version',0) != ngo.membership_access_version:
            return None, None
    return role, ngo

def navigation(request):
    role, _ = access(request)
    return {'studio_link': LINKS.get(role)}

@never_cache
@ensure_csrf_cookie
@require_GET
def page(request, required):
    if not request.user.is_authenticated:
        return redirect('web_login')
    role, ngo = access(request)
    if role != required:
        return HttpResponseForbidden('This workspace is restricted to its assigned role.')
    return render(request, 'studio.html', {'studio_role':role, 'tenant':ngo.full_name, 'tool_name':LINKS[role][1]})

# Each request is bound to the signed-in tenant and the fixed bilingual V1 draft.
EVENTS = {'submit':'campaign_v1_pending','approve':'campaign_v1_approved','return':'campaign_v1_returned'}

def latest(ngo):
    event = NgoActivity.objects.filter(ngo=ngo,action__in=EVENTS.values()).first()
    return {'stage':event.action.split('_')[-1] if event else 'draft',
            'revision':event.pk if event else 0,
            'updated':event.created_at.isoformat() if event else None}

class Campaign(APIView):
    authentication_classes = [MobileAuthentication, SessionAuthentication]

    def identity(self, request):
        role, ngo = access(request)
        if role not in ('ngo','ngo-admin'):
            raise PermissionDenied('Active NGO access required.')
        return role, ngo

    def get(self, request):
        _, ngo = self.identity(request)
        return Response(latest(ngo), headers={'Cache-Control':'no-store'})

    @transaction.atomic
    def post(self, request):
        role, ngo = self.identity(request)
        ngo = RegistrationApplication.objects.select_for_update().get(pk=ngo.pk)
        action = request.data.get('action')
        if action not in ('approve','return','submit') or (action!='submit' and role!='ngo-admin'):
            raise PermissionDenied('Only the assigned NGO administrator reviews this campaign.')
        current = latest(ngo)
        if current['revision'] != request.data.get('revision'):
            return Response({'detail':'Refresh to review the latest version.'},status=409)
        if not ngo.full_access or (action=='submit') == (current['stage']=='pending'):
            raise ValidationError('Review the current status first.')
        NgoActivity.objects.create(ngo=ngo, actor=request.user, action=EVENTS[action])
        return Response(latest(ngo))
