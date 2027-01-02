"""One role-aware API contract, exposed to Flutter and same-origin web clients."""
from importlib import import_module
from django.http import HttpResponse
from django.utils.http import content_disposition_header
from django.conf import settings
from django.shortcuts import render, redirect
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.decorators.cache import never_cache
from rest_framework.authentication import SessionAuthentication
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.exceptions import PermissionDenied, NotFound, APIException
from rest_framework.parsers import JSONParser, MultiPartParser, FormParser
from .authentication import MobileAuthentication
from .workflow_common import context

MODULES={
    'participants':('Sponsor and provider records','organization_service','portal_participants',('ngo',)),
    'food':('Food redistribution','food_service','workflows',('restaurant','ngo','beneficiary','admin')),
    'lab':('Laboratory and appointments','lab_service','workflows',('lab','beneficiary')),
    'pharmacy':('Prescriptions and pharmacy','pharmacy_service','workflows',('pharmacy','beneficiary')),
    'donations':('Donations and funds','finance_service','workflows',('sponsor','ngo','admin')),
    'feedback':('Service feedback','feedback_service','workflows',('beneficiary','ngo','lab','pharmacy','admin')),
    'assistant':('CareGrid help','feedback_service','assistant',('beneficiary','ngo','restaurant','sponsor','lab','pharmacy','admin','membership')),
    'notifications':('Notifications','notification_service','workflows',('beneficiary','ngo','restaurant','sponsor','lab','pharmacy','admin','membership')),
    'complaints':('Complaint resolution','admin_service','workflows',('admin',)),
    'oversight':('Account oversight','admin_service','oversight',('admin',)),
    'licenses':('NGO license oversight','organization_service','portal_oversight',('admin',)),
    'audit':('Activity history','admin_service','audit',('admin','ngo')),
}

def available(ctx):
    return [{'id':key,'label':label} for key,(label,service,mod,roles) in MODULES.items() if ctx.role in roles]

def resolve(ctx,module):
    if module not in MODULES: raise NotFound('Unknown module.')
    _,service,mod,roles=MODULES[module]
    if ctx.role not in roles: raise PermissionDenied('Role not permitted.')
    if module in ('licenses','participants'): return import_module(f'services.organization_service.apps.ngos.{mod}')
    return import_module(f'services.{service}.apps.live_workflows.{mod}')

class WorkflowAPI(APIView):
    authentication_classes=[MobileAuthentication,SessionAuthentication]
    parser_classes=[JSONParser,MultiPartParser,FormParser]
    def _context(self,request):
        if not settings.CAREGRID_INTEGRATED_ADMIN or settings.CAREGRID_SHARED_CORE:
            raise PermissionDenied('Consolidated portal mode is required.')
        ctx=context(request.user)
        if ctx.role=='ngo' and request.session.get('cg_membership_version',0)!=ctx.ngo.membership_access_version:
            raise PermissionDenied('Sign in again; membership session revoked.')
        return ctx
    def get(self,request,module=None,pk=None):
        ctx=self._context(request)
        if not module: return Response({'modules':available(ctx),'role':ctx.role})
        if module == "aid":
            from .aid_portal import aid_summary
            return Response(aid_summary(ctx, request.query_params))
        handler=resolve(ctx,module)
        if pk is None:
            if module == 'food' and 'assignment' in request.query_params:
                return Response(handler.load(ctx, assignment_id=request.query_params['assignment']))
            return Response(handler.load(ctx))
        if not hasattr(handler,'download'): raise NotFound()
        data,mime,name=handler.download(ctx,pk)
        ext={'application/pdf':'.pdf','image/jpeg':'.jpg','image/png':'.png'}[mime]
        response=HttpResponse(data,content_type=mime)
        response['Content-Disposition']=content_disposition_header(True,name+ext)
        response['X-Content-Type-Options']='nosniff'
        return response
    def post(self,request,module=None,pk=None):
        ctx=self._context(request)
        if not module or pk is not None: raise NotFound()
        if module == "aid":
            from .aid_portal import aid_change
            return Response(aid_change(ctx, request.data))
        handler=resolve(ctx,module)
        action=request.data.get('action')
        if not isinstance(action,str): raise NotFound('Unknown action.')
        result = handler.perform(ctx,action,request.data.get('record_id'),request.data,request.FILES)
        if module == 'food' and action in ('create', 'edit', 'cancel', 'suspend', 'resume'):
            return Response({'ok': True, 'record_id': str(result.pk)})
        return Response({'ok':True})

@never_cache
@ensure_csrf_cookie
def workspace(request):
    if not request.user.is_authenticated: return redirect('web_login')
    try:
        if settings.CAREGRID_SHARED_CORE or not settings.CAREGRID_INTEGRATED_ADMIN:
            raise PermissionDenied('Consolidated portal mode is required.')
        ctx=context(request.user)
        if ctx.role=='ngo' and request.session.get('cg_membership_version',0)!=ctx.ngo.membership_access_version: raise PermissionDenied('Sign in again.')
    except APIException as exc:
        return render(request,'workflows/workspace.html',{'error':str(exc.detail)},status=403)
    if ctx.role == "ngo":
        from django.urls import reverse
        from .ngo_sections import LEGACY_MODULES
        section = LEGACY_MODULES.get(request.GET.get("module"), "overview")
        return redirect(reverse("registration_account") + "?section=" + section)
    return render(request,'workflows/workspace.html',{'modules':available(ctx),'role':ctx.role,'mobile_backend_connected':True})
