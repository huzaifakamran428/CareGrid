from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError
from mobile_api.workflow_common import *
from .models import LabTest, Booking

def tests(ctx):
    require(ctx,'lab','beneficiary')
    qs=LabTest.objects.filter(ngo=ctx.ngo).select_related('lab')
    return qs.filter(lab=ctx.user) if ctx.role=='lab' else qs.filter(enabled=True,starts_at__gt=timezone.now(),lab__is_active=True,lab__registrationapplication__status='approved')

def bookings(ctx):
    qs=Booking.objects.filter(ngo=ctx.ngo).select_related('test','beneficiary')
    return qs.filter(test__lab=ctx.user) if ctx.role=='lab' else qs.filter(beneficiary=ctx.user)

def load(ctx):
    forms=[]
    if ctx.role=='lab': forms=[form('create_test','Add diagnostic test and slot',[field('name','Test name'),field('instructions','Preparation instructions',required=False),field('price','Price (PKR)','number'),field('starts_at','Slot date/time (UTC)','datetime'),field('capacity','Capacity','number')])]
    rows=[]
    for obj in tests(ctx).order_by('starts_at')[:100]:
        actions=[]
        if ctx.role=='lab' and obj.enabled: actions=[form('disable','Close slot')]
        if ctx.role=='beneficiary': actions=[form('book','Request booking')]
        rows.append(record(obj,obj.name,{'Type':'Diagnostic slot','Lab':obj.lab.get_full_name() or obj.lab.get_username(),'Starts (UTC)':obj.starts_at,'Price (PKR)':obj.price,'Capacity':obj.capacity,'Booked':obj.bookings.exclude(status__in=['cancelled','rejected']).count(),'Status':'Open' if obj.enabled else 'Closed','Instructions':obj.instructions},actions))
    for b in bookings(ctx).defer('report').order_by('-created_at')[:100]:
        actions=[]
        if ctx.role=='lab' and b.status=='requested': actions=[form('approve','Approve appointment'),form('reject','Reject appointment')]
        if ctx.role=='lab' and b.status=='approved': actions=[form('complete','Upload report and complete',[field('report','Diagnostic report (PDF/JPEG/PNG)','file')])]
        if ctx.role=='beneficiary' and b.status in ('requested','approved'): actions=[form('cancel','Cancel appointment')]
        details={'Type':'Booking','Slot':b.test.starts_at,'Status':b.status,'Price (PKR)':b.price}
        if ctx.role=='lab': details['Patient']=b.beneficiary.get_full_name() or b.beneficiary.get_username()
        rows.append(record(b,b.test.name,details,actions,download=bool(b.report_type)))
    return page('Laboratory and appointments',forms,rows,'Book a diagnostic slot, review requests, and exchange private reports.')

@transaction.atomic
def perform(ctx,action,pk,data,files):
    require(ctx,'beneficiary','lab',write=True)
    if action=='create_test':
        require(ctx,'lab',write=True)
        obj=LabTest.objects.create(lab=ctx.user,ngo=ctx.ngo,name=text(data,'name',160),instructions=text(data,'instructions',500,False),price=money(data,'price'),starts_at=future(data,'starts_at'),capacity=integer(data,'capacity',1,500))
    elif action=='disable':
        require(ctx,'lab',write=True); obj=get(tests(ctx).select_related(None),pk,True); obj.enabled=False; obj.save(update_fields=['enabled'])
    elif action=='book':
        require(ctx,'beneficiary',write=True); beneficiary_card_required(ctx)
        t=get(tests(ctx).select_related(None),pk,True)
        if t.bookings.exclude(status__in=['cancelled','rejected']).count()>=t.capacity or t.bookings.filter(beneficiary=ctx.user).exclude(status__in=['cancelled','rejected']).exists():
            raise ValidationError('Slot is full or already booked.')
        obj=Booking.objects.create(test=t,beneficiary=ctx.user,ngo=ctx.ngo,price=t.price)
        notice(t.lab,f'New booking: {t.name}')
    else:
        obj=get(bookings(ctx).select_related(None),pk,True)
        if action in ('approve','reject') and ctx.role=='lab' and obj.status=='requested':
            obj.status='approved' if action=='approve' else 'rejected'
        elif action=='complete' and ctx.role=='lab' and obj.status=='approved':
            obj.report,obj.report_type=upload(files,'report'); obj.status='completed'
        elif action=='cancel' and ctx.role=='beneficiary' and obj.status in ('requested','approved'):
            obj.status='cancelled'
        else: raise ValidationError('Invalid booking action or status.')
        obj.save(); notice(obj.beneficiary if ctx.role=='lab' else obj.test.lab,f'Booking {obj.status}: {obj.test.name}')
    audit(ctx,'lab.'+action,obj)

def download(ctx,pk):
    require(ctx,'beneficiary','lab')
    b=get(bookings(ctx),pk)
    if not b.report_type: raise NotFound('No report available.')
    return bytes(b.report),b.report_type,'diagnostic-report'
