from drf_spectacular.types import OpenApiTypes
from rest_framework.parsers import MultiPartParser, FormParser
from rest_framework.decorators import parser_classes
from drf_spectacular.utils import extend_schema, inline_serializer, OpenApiParameter
import uuid
from datetime import timedelta
from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from django.core import signing
from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.files.storage import FileSystemStorage
from django.conf import settings
from django.http import FileResponse
from rest_framework import serializers, status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.exceptions import ValidationError, PermissionDenied
from django.shortcuts import get_object_or_404
from caregrid_common.sprint2_auth import require_role, tenant
from services.auth_service.apps.accounts.models import LoginToken
from services.organization_service.apps.ngos.models import NGO, NGOMembership, NGOProfile, OrganizationDocument, ServiceProvider, NGOProviderAssociation
from services.organization_service.apps.sponsors.models import Sponsor, SponsorAccount
from services.beneficiary_service.apps.beneficiaries.models import Beneficiary, DigitalID, BeneficiaryApplication, ApplicationDocument
from services.subscription_service.apps.licensing.models import SubscriptionPlan, NGOSubscription, Trial, TrialRegistration, SubscriptionHistory
from services.admin_service.apps.audit_logs.models import AuditLog, ActivityLog

def serializer(model, fields):
    return type(model.__name__+'Serializer',(serializers.ModelSerializer,),{'Meta':type('Meta',(),{'model':model,'fields':fields})})
def create(model, fields, data, **extra):
    s=serializer(model,fields)(data=data); s.is_valid(raise_exception=True); return s.save(**extra)
def output(obj, fields='__all__'):
    return serializer(type(obj),fields)(obj).data

def log(request, ngo, action, obj):
    common=dict(ngo_reference_id=ngo.pk,action=action)
    AuditLog.objects.create(**common,actor_reference_id=request.user.pk,affected_entity=type(obj).__name__,affected_record=str(obj.pk),outcome='success')
    ActivityLog.objects.create(**common,user_reference_id=request.user.pk,entity_type=type(obj).__name__,entity_reference=str(obj.pk),description=action)

def provision(data, role):
    s=serializers.Serializer(); username=data.get('username'); password=data.get('password')
    if not isinstance(username,str) or not username or not isinstance(password,str): raise ValidationError('username and password required')
    try: validate_password(password)
    except DjangoValidationError as e: raise ValidationError(e.messages)
    User=get_user_model()
    if User.objects.using('identity').filter(username=username).exists(): raise ValidationError('Username unavailable')
    return User.objects.db_manager('identity').create_user(username=username,password=password,role=role)

@extend_schema(
    request=inline_serializer(
        name="Sprint2LoginRequest",
        fields={
            "username": serializers.CharField(),
            "password": serializers.CharField(write_only=True),
        },
    ),
    responses={
        200: inline_serializer(
            name="Sprint2LoginResponse",
            fields={
                "token": serializers.CharField(),
                "role": serializers.CharField(),
            },
        ),
    },
    auth=[],
)
@api_view(["POST"])
@permission_classes([AllowAny])
def login(request):
    user = get_user_model().objects.using("identity").filter(
        username=request.data.get("username")
    ).first()

    if (
        not user
        or not user.is_active
        or not isinstance(request.data.get("password"), str)
        or not user.check_password(request.data["password"])
    ):
        raise PermissionDenied("Invalid credentials")

    token = LoginToken.objects.using("identity").create(user=user)

    return Response({
        "token": signing.dumps(
            {"token": str(token.pk)},
            salt="caregrid-api"
        ),
        "role": user.role,
    })
@api_view(['POST'])
def logout(request):
    request.auth.delete(using='identity'); return Response(status=204)

def license_for(ngo, read_only=False):
    sub=NGOSubscription.objects.filter(ngo=ngo,subscription_status='active',start_date__lte=timezone.localdate(),expiry_date__gt=timezone.localdate()).select_related('plan').first()
    if not sub: raise PermissionDenied('No valid license')
    if not read_only and sub.plan.plan_type=='trial' and timezone.localdate()>=sub.start_date+timedelta(days=5): raise PermissionDenied('Trial full access ended; renew to unlock features')
    return sub

@extend_schema(
    request=inline_serializer(
        name="NGOOnboardingRequest",
        fields={
            "name": serializers.CharField(),
            "registration_number": serializers.CharField(),
            "email": serializers.EmailField(),
            "phone": serializers.CharField(),
            "address": serializers.CharField(),
            "username": serializers.CharField(),
            "password": serializers.CharField(
                write_only=True, min_length=12
            ),
        },
    ),
    responses={201: serializer(NGO, "__all__")},
)
@api_view(["POST"])
def onboard(request):
    require_role(request,'membership_admin')
    with transaction.atomic(using='identity'), transaction.atomic():
        ngo=create(NGO,['name','registration_number','email','phone','address'],request.data,status='pending')
        user=provision(request.data,'ngo')
        NGOMembership.objects.create(ngo=ngo,user_reference_id=user.pk,designation='admin',status='pending')
        log(request,ngo,'onboard',ngo)
    return Response(output(ngo),status=201)

@api_view(['POST'])
def ngo_state(request, pk, action):
    require_role(request,'membership_admin')
    with transaction.atomic():
        ngo=get_object_or_404(NGO.objects.select_for_update(),pk=pk)
        transitions={'activate':('pending','active'),'suspend':('active','disabled'),'reactivate':('disabled','active')}
        if action not in transitions or ngo.status!=transitions[action][0]: raise ValidationError('Invalid transition')
        ngo.status=transitions[action][1]; ngo.save(update_fields=['status'])
        NGOMembership.objects.filter(ngo=ngo).update(status='active' if ngo.status=='active' else 'disabled')
        if action=='activate':
            today=timezone.localdate(); from services.organization_service.apps.ngos.domain import plus_months
            end=plus_months(today,1)
            plan,_=SubscriptionPlan.objects.get_or_create(plan_type='trial',defaults=dict(plan_name='Free trial',duration=30,price=0,beneficiary_limit=5))
            sub=NGOSubscription.objects.create(ngo=ngo,plan=plan,start_date=today,expiry_date=end,subscription_status='active',purchased_price=0)
            Trial.objects.create(subscription=sub,trial_start_date=today,trial_end_date=end)
        log(request,ngo,action,ngo)
    return Response(output(ngo))

@extend_schema(
    methods=["GET"],
    responses={200: serializer(NGOProfile, "__all__")},
)
@extend_schema(
    methods=["PATCH"],
    request=inline_serializer(
        name="NGOProfileUpdateRequest",
        fields={
            "description": serializers.CharField(),
            "website": serializers.URLField(required=False),
            "contact_person": serializers.CharField(),
        },
    ),
    responses={200: serializer(NGOProfile, "__all__")},
)
@api_view(["GET", "PATCH"])
def profile(request):
    ngo=tenant(request); license_for(ngo)
    if request.method=='PATCH':
        license_for(ngo)
        s=serializer(NGOProfile,['description','logo','website','contact_person'])(NGOProfile.objects.filter(ngo=ngo).first(),data=request.data); s.is_valid(raise_exception=True); obj=s.save(ngo=ngo); log(request,ngo,'profile_update',obj)
    return Response(output(ngo)|{'profile':output(ngo.profile) if hasattr(ngo,'profile') else None})
@api_view(['GET'])
def dashboard(request):
    ngo=tenant(request); sub=NGOSubscription.objects.filter(ngo=ngo).order_by('-expiry_date').first()
    return Response({'beneficiaries':Beneficiary.objects.filter(ngo=ngo).count(),'sponsors':SponsorAccount.objects.filter(ngo=ngo).count(),'providers':NGOProviderAssociation.objects.filter(ngo=ngo).count(),'subscription':output(sub) if sub else None,'license_valid':bool(sub and sub.subscription_status=='active' and sub.start_date<=timezone.localdate()<sub.expiry_date)})
@extend_schema(
    request=inline_serializer(
        name="NGOLicenseRenewalRequest",
        fields={
            "plan_id": serializers.UUIDField(),
        },
    ),
    responses={
        201: serializer(NGOSubscription, "__all__"),
    },
)
@api_view(["POST"])
def renew(request,pk):
    require_role(request,'membership_admin')
    with transaction.atomic():
        ngo=get_object_or_404(NGO.objects.select_for_update(),pk=pk); plan=get_object_or_404(SubscriptionPlan,pk=request.data.get('plan_id'),plan_type='annual',status='active')
        today=timezone.localdate(); old=NGOSubscription.objects.filter(ngo=ngo,subscription_status='active').first(); start=max(today,old.expiry_date) if old and old.plan.plan_type=='annual' else today
        if old:
            old.subscription_status='disabled'; old.save(update_fields=['subscription_status']); SubscriptionHistory.objects.create(subscription=old,action='renew',previous_status='active',new_status='disabled',changed_by_reference_id=request.user.pk)
        try: end=start.replace(year=start.year+1)
        except ValueError: end=start.replace(year=start.year+1,day=28)
        sub=NGOSubscription.objects.create(ngo=ngo,plan=plan,start_date=today,expiry_date=end,subscription_status='active',purchased_price=plan.price)
        log(request,ngo,'renew',sub)
    return Response(output(sub),status=201)

BEN=['full_name','cnic','date_of_birth','gender','phone','address']
@extend_schema(
    methods=["POST"],
    request=inline_serializer(
        name="BeneficiaryRegistrationRequest",
        fields={
            "full_name": serializers.CharField(),
            "cnic": serializers.CharField(max_length=13),
            "date_of_birth": serializers.DateField(),
            "gender": serializers.CharField(),
            "phone": serializers.CharField(),
            "address": serializers.CharField(),
            "username": serializers.CharField(required=False),
            "password": serializers.CharField(
                required=False,
                write_only=True,
                min_length=12
            ),
        },
    ),
    responses={201: serializer(Beneficiary, "__all__")},
)
@api_view(["GET", "POST"])
def beneficiaries(request):
    ngo=tenant(request); license_for(ngo,read_only=request.method=='GET')
    if request.method=='GET':
        qs=Beneficiary.objects.filter(ngo=ngo)
        for param,field in [('name','full_name__icontains'),('cnic','cnic'),('digital_id','digitalid__unique_code')]:
            if request.query_params.get(param): qs=qs.filter(**{field:request.query_params[param]})
        return Response(serializer(Beneficiary,'__all__')(qs.distinct(),many=True).data)
    with transaction.atomic(using='identity'), transaction.atomic():
        NGO.objects.select_for_update().get(pk=ngo.pk); sub=license_for(ngo)
        trial=Trial.objects.filter(subscription=sub).first()
        if trial and TrialRegistration.objects.filter(trial=trial).count()>=trial.beneficiary_limit: raise ValidationError('Trial beneficiary limit reached')
        obj=create(Beneficiary,BEN,request.data,ngo=ngo)
        if request.data.get("username") or request.data.get("password"):
            user=provision(request.data,"beneficiary"); obj.user_reference_id=user.pk; obj.save(update_fields=["user_reference_id"])
        if trial: TrialRegistration.objects.create(trial=trial,beneficiary=obj)
        log(request,ngo,'beneficiary_create',obj)
    return Response(output(obj),status=201)
@api_view(['GET','PATCH'])
def beneficiary(request,pk):
    ngo=tenant(request); license_for(ngo,read_only=request.method=='GET'); obj=get_object_or_404(Beneficiary,pk=pk,ngo=ngo)
    if request.method=='PATCH':
        s=serializer(Beneficiary,BEN)(obj,data=request.data,partial=True); s.is_valid(raise_exception=True); s.save(); log(request,ngo,'beneficiary_update',obj)
    return Response(output(obj))
@api_view(['GET'])
def self_record(request):
    require_role(request,'beneficiary'); obj=get_object_or_404(Beneficiary,user_reference_id=request.user.pk,account_status='active'); return Response(output(obj)|{'digital_ids':serializer(DigitalID,'__all__')(DigitalID.objects.filter(beneficiary=obj),many=True).data})
@extend_schema(
    request=inline_serializer(
        name="BeneficiaryApplicationRequest",
        fields={
            "employment_status": serializers.CharField(),
            "monthly_income": serializers.DecimalField(
                max_digits=12,
                decimal_places=2
            ),
            "household_size": serializers.IntegerField(min_value=1),
            "assistance_reason": serializers.CharField()
        }
    ),
    responses={
        201: serializer(BeneficiaryApplication, "__all__")
    }
)
@api_view(["POST"])
def application(request,pk):
    ngo=tenant(request); license_for(ngo); obj=get_object_or_404(Beneficiary,pk=pk,ngo=ngo)
    app=create(BeneficiaryApplication,['employment_status','monthly_income','household_size','assistance_reason'],request.data,beneficiary=obj,reference_number=uuid.uuid4().hex); log(request,ngo,'application_create',app); return Response(output(app),status=201)
@api_view(['POST'])
def approve(request,pk):
    ngo=tenant(request); license_for(ngo); app=get_object_or_404(BeneficiaryApplication,pk=pk,beneficiary__ngo=ngo,application_status='pending')
    if not ApplicationDocument.objects.filter(application=app).exists(): raise ValidationError('Supporting document required')
    app.application_status='approved'; app.reviewed_at=timezone.now(); app.reviewed_by_reference_id=request.user.pk; app.save(); log(request,ngo,'application_approve',app); return Response(output(app))
@api_view(['POST'])
def digital(request,pk,action):
    ngo=tenant(request); sub=license_for(ngo)
    with transaction.atomic():
        obj=get_object_or_404(Beneficiary.objects.select_for_update(),pk=pk,ngo=ngo)
        if action=='issue':
            if not BeneficiaryApplication.objects.filter(beneficiary=obj,application_status='approved').exists(): raise ValidationError('Approval required')
            if DigitalID.objects.filter(beneficiary=obj,card_status__in=['active','blocked']).exists(): raise ValidationError('Card already exists')
            from caregrid_common.card_codes import ngo_card_prefix
            card=DigitalID.objects.create(beneficiary=obj,unique_code=ngo_card_prefix(ngo.name)+'-'+uuid.uuid4().hex.upper()); obj.account_status='active'; obj.save(update_fields=['account_status'])
        else:
            states={'block':('active','blocked'),'reactivate':('blocked','active')}
            if action not in states: raise ValidationError('Invalid action')
            card=get_object_or_404(DigitalID,beneficiary=obj,card_status=states[action][0]); card.card_status=states[action][1]; card.save(update_fields=['card_status','updated_at'])
        log(request,ngo,action,card)
    return Response(output(card),status=201 if action=='issue' else 200)

def storage(): return FileSystemStorage(location=settings.BASE_DIR/'private_uploads' if hasattr(settings,'BASE_DIR') else settings.BACKEND_DIR/'private_uploads')
@extend_schema(
    request={
        "multipart/form-data": inline_serializer(
            name="DocumentUploadRequest",
            fields={
                "document_type": serializers.CharField(),
                "file": serializers.FileField(),
            },
        )
    },
    responses={
        201: inline_serializer(
            name="DocumentUploadResponse",
            fields={
                "id": serializers.UUIDField(),
            },
        )
    },
)
@api_view(["POST"])
@parser_classes([MultiPartParser, FormParser])
def upload(request,pk,kind):
    if kind=='ngo':
        require_role(request,'membership_admin'); ngo=get_object_or_404(NGO,pk=pk); model=OrganizationDocument; extra={'ngo':ngo}
    elif kind=='application':
        ngo=tenant(request); license_for(ngo); app=get_object_or_404(BeneficiaryApplication,pk=pk,beneficiary__ngo=ngo); model=ApplicationDocument; extra={'application':app}
    else: raise ValidationError('Invalid document kind')
    f=request.FILES.get('file'); dtype=request.data.get('document_type')
    if not f or f.size>10*1024*1024 or not dtype or len(dtype)>40: raise ValidationError('Document type and file up to 10 MB required')
    key=storage().save(uuid.uuid4().hex,f); obj=model.objects.create(document_type=dtype,storage_reference=key,**extra); log(request,ngo,'document_upload',obj); return Response({'id':obj.pk},status=201)
@api_view(['GET'])
def download(request,pk,kind):
    if kind=='ngo':
        require_role(request,'membership_admin'); obj=get_object_or_404(OrganizationDocument,pk=pk,ngo__isnull=False)
    elif kind=='application':
        ngo=tenant(request); license_for(ngo); obj=get_object_or_404(ApplicationDocument,pk=pk,application__beneficiary__ngo=ngo)
    else: raise ValidationError('Invalid document kind')
    return FileResponse(storage().open(obj.storage_reference,'rb'),as_attachment=True,filename='document')
@api_view(['POST'])
def participant(request,kind):
    ngo=tenant(request); sub=license_for(ngo)
    if sub.plan.plan_type!="annual": raise PermissionDenied("Active annual license required")
    with transaction.atomic(using='identity'),transaction.atomic():
        if kind=='sponsor':
            obj=create(Sponsor,['full_name','organization_name','email','phone','sponsor_type'],request.data); user=provision(request.data,'sponsor'); SponsorAccount.objects.create(sponsor=obj,ngo=ngo,user_reference_id=user.pk,account_number=uuid.uuid4().hex)
        elif kind=='provider':
            obj=create(ServiceProvider,['provider_type','name','contact_person','email','phone','address'],request.data); NGOProviderAssociation.objects.create(ngo=ngo,provider=obj)
        else: raise ValidationError('Invalid participant kind')
        log(request,ngo,'participant_create',obj)
    return Response(output(obj),status=201)
@extend_schema(
    parameters=[
        OpenApiParameter(
            name="action",
            type=str,
            location=OpenApiParameter.QUERY,
            required=False,
            description="Filter history by action",
        ),
        OpenApiParameter(
            name="ngo",
            type=serializers.UUIDField,
            location=OpenApiParameter.QUERY,
            required=False,
            description="Filter history by NGO ID",
        ),
    ],
)
@extend_schema(
    parameters=[
        OpenApiParameter(
            name="action",
            type=str,
            location=OpenApiParameter.QUERY,
            required=False,
            description="Filter history by action",
        ),
        OpenApiParameter(
            name="ngo",
            type=OpenApiTypes.UUID,
            location=OpenApiParameter.QUERY,
            required=False,
            description="Filter history by NGO ID",
        ),
    ],
)
@api_view(["GET"])
def history(request,kind):
    require_role(request,'ngo','membership_admin','system_admin'); model=AuditLog if kind=='audit' else ActivityLog
    if kind not in ('audit','activity'): raise ValidationError('Invalid history kind')
    qs=model.objects.all()
    if request.user.role=='ngo':
        ngo=tenant(request); license_for(ngo); qs=qs.filter(ngo_reference_id=ngo.pk)
    elif request.query_params.get('ngo'): qs=qs.filter(ngo_reference_id=request.query_params['ngo'])
    if request.query_params.get('action'): qs=qs.filter(action__icontains=request.query_params['action'])
    return Response(serializer(model,'__all__')(qs.order_by('-timestamp')[:200],many=True).data)
