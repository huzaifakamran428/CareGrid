"""Shared interface, validation and authorization for the consolidated portal."""
from dataclasses import dataclass
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError as DjangoValidationError
from django.utils import timezone
from django.db import transaction
from django.conf import settings
from rest_framework import serializers
from rest_framework.exceptions import PermissionDenied, NotFound, ValidationError
from .models import RegistrationApplication as Application, Beneficiary, NgoAdministrator
from .registration import ngo_for_user, membership_admin, read_document
from .roles import mobile_role

@dataclass
class Context:
    user: object
    role: str
    ngo: object = None
    can_manage: bool = False

def context(user):
    if not user.is_authenticated or not user.is_active:
        raise PermissionDenied('Sign in required.')
    if user.is_superuser and user.is_staff:
        return Context(user, 'admin', can_manage=True)
    if membership_admin(user):
        return Context(user, 'membership')
    if settings.CAREGRID_SHARED_CORE:
        raise PermissionDenied('This workflow needs the consolidated PostgreSQL portal mode.')
    ngo = ngo_for_user(user)
    if ngo:
        if not ngo.full_access:
            raise PermissionDenied('Active NGO service access required.')
        return Context(user, 'ngo', ngo, NgoAdministrator.objects.filter(ngo=ngo,user=user).exists())
    if user.is_staff:
        raise PermissionDenied('Role not permitted.')
    app = Application.objects.filter(user=user, status='approved').select_related('requested_ngo').first()
    if app and app.role in ('restaurant','sponsor','lab','pharmacy'):
        if app.requested_ngo and app.requested_ngo.full_access:
            return Context(user, app.role, app.requested_ngo, True)
    if mobile_role(user) == 'beneficiary':
        b = Beneficiary.objects.get(user=user)
        try:
            ngo = Application.objects.filter(pk=b.ngo_reference,role='ngo',status='approved').first()
        except (ValueError, DjangoValidationError):
            # Legacy textual NGO identifiers are not portal tenant identifiers.
            ngo = None
        if ngo and ngo.full_access:
            return Context(user, 'beneficiary', ngo, True)
    raise PermissionDenied('An approved account at an active NGO is required.')

def require(ctx, *roles, write=False):
    if ctx.role not in roles or (write and not ctx.can_manage):
        raise PermissionDenied('This action is not permitted.')

def get(qs, pk, lock=False):
    try:
        if lock:
            qs = qs.select_for_update()
        return qs.get(pk=pk)
    except (qs.model.DoesNotExist, ValueError, TypeError, DjangoValidationError):
        raise NotFound('Record not found.')

def participants(ctx, *roles):
    return Application.objects.filter(requested_ngo=ctx.ngo, status='approved',role__in=roles,user__is_active=True).select_related('user').order_by('full_name')

def choice_options(qs, label):
    return [{'value':str(row.pk),'label':str(label(row))} for row in qs[:200]]

def field(name,label,kind='text',required=True,options=None):
    f={'name':name,'label':label,'kind':kind,'required':required}
    if options is not None: f['options']=options
    return f

def form(action,label,fields=None):
    return {'action':action,'label':label,'fields':fields or []}

def record(obj,title,details,actions=None,download=False):
    return {'id':str(obj.pk),'title':title,'details':{key:str(value if value is not None else '') for key,value in details.items()},'actions':actions or [],'download':download}

def page(title,forms,records,description=''):
    return {'title':title,'description':description,'forms':forms,'records':records}

def text(data,key,max_length=200,required=True,min_length=1):
    f=serializers.CharField(max_length=max_length,min_length=min_length if required else 0,allow_blank=not required,required=required)
    return f.run_validation(data.get(key, '' if not required else serializers.empty))

def integer(data,key,minimum=1,maximum=100000):
    return serializers.IntegerField(min_value=minimum,max_value=maximum).run_validation(data.get(key,serializers.empty))

def money(data,key,positive=False):
    from decimal import Decimal
    return serializers.DecimalField(max_digits=10,decimal_places=2,min_value=Decimal('0.01' if positive else '0')).run_validation(data.get(key,serializers.empty))

def future(data,key):
    value=serializers.DateTimeField().run_validation(data.get(key,serializers.empty))
    if value <= timezone.now():
        raise ValidationError({key:'Choose a future date and time.'})
    return value

def audit(ctx, action, obj, *, target_ngo=None):
    from services.admin_service.apps.live_workflows.models import WorkflowAudit
    WorkflowAudit.objects.create(
        actor=ctx.user, ngo=target_ngo if target_ngo is not None else ctx.ngo,
        action=action, record=str(obj.pk),
    )

def notice(user,text,*,workflow_link=""):
    from services.notification_service.apps.live_workflows.models import Notice
    Notice.objects.create(recipient=user,text=text[:300],workflow_link=workflow_link)

def beneficiary_card_required(ctx):
    b=Beneficiary.objects.filter(user=ctx.user,account_status='active',card_status='active',digital_id__isnull=False,issued_at__isnull=False,expires_at__gte=timezone.localdate()).exclude(digital_id='').first()
    if not b:
        raise PermissionDenied('An active Digital ID is required for this service.')
    return b

def upload(files,key):
    doc=read_document(key,files.get(key))
    return doc['content'],doc['content_type']
