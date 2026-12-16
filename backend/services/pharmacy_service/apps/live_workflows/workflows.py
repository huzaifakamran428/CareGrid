from django.db import transaction
from rest_framework.exceptions import ValidationError
from mobile_api.workflow_common import *
from .models import Prescription

def rows(ctx):
    require(ctx,'beneficiary','pharmacy')
    qs=Prescription.objects.filter(ngo=ctx.ngo).select_related('pharmacy','beneficiary')
    return qs.filter(beneficiary=ctx.user) if ctx.role=='beneficiary' else qs.filter(pharmacy=ctx.user)

def load(ctx):
    forms=[]; items=[]
    if ctx.role=='beneficiary':
        forms=[form('submit','Upload prescription',[field('pharmacy','Approved pharmacy','select',options=choice_options(participants(ctx,'pharmacy'),lambda x:x.full_name)),field('note','Notes',required=False),field('document','Prescription (PDF/JPEG/PNG)','file')])]
    for p in rows(ctx).defer('document').order_by('-created_at')[:100]:
        actions=[]
        if ctx.role=='pharmacy' and p.status=='submitted':
            actions=[form('review','Review and quote',[field('quoted_amount','Quoted price (PKR)','number'),field('pharmacy_note','Review note')]),form('reject','Reject',[field('pharmacy_note','Reason')])]
        if ctx.role=='pharmacy' and p.status=='reviewed': actions=[form('dispense','Confirm dispensing',[field('pharmacy_note','Dispensing note')])]
        if ctx.role=='beneficiary' and p.status=='submitted': actions=[form('cancel','Cancel')]
        d={'Status':p.status,'Pharmacy':p.pharmacy.get_full_name() or p.pharmacy.get_username(),'Note':p.note,'Review':p.pharmacy_note,'Quoted price (PKR)':p.quoted_amount,'Submitted':p.created_at}
        if ctx.role=='pharmacy': d['Patient']=p.beneficiary.get_full_name() or p.beneficiary.get_username()
        items.append(record(p,'Prescription '+str(p.pk),d,actions,True))
    return page('Prescriptions and pharmacy',forms,items,'Private prescription handoff and manually reviewed dispensing. No automated clinical approval.')

@transaction.atomic
def perform(ctx,action,pk,data,files):
    require(ctx,'beneficiary','pharmacy',write=True)
    if action=='submit':
        require(ctx,'beneficiary',write=True); beneficiary_card_required(ctx)
        p=get(participants(ctx,'pharmacy'),data.get('pharmacy'))
        content,mime=upload(files,'document')
        obj=Prescription.objects.create(beneficiary=ctx.user,pharmacy=p.user,ngo=ctx.ngo,note=text(data,'note',500,False),document=content,document_type=mime)
        notice(p.user,'A new prescription is awaiting review.')
    else:
        obj=get(rows(ctx).select_related(None),pk,True)
        if action=='review' and ctx.role=='pharmacy' and obj.status=='submitted':
            obj.quoted_amount=money(data,'quoted_amount'); obj.pharmacy_note=text(data,'pharmacy_note',500); obj.status='reviewed'
        elif action=='reject' and ctx.role=='pharmacy' and obj.status=='submitted':
            obj.pharmacy_note=text(data,'pharmacy_note',500); obj.status='rejected'
        elif action=='dispense' and ctx.role=='pharmacy' and obj.status=='reviewed':
            p=Beneficiary.objects.filter(user=obj.beneficiary,ngo_reference=str(ctx.ngo.pk),account_status='active',card_status='active',issued_at__isnull=False,expires_at__gte=timezone.localdate()).exclude(digital_id__isnull=True).exclude(digital_id='').first()
            if not p: raise ValidationError('Beneficiary eligibility is no longer active.')
            obj.pharmacy_note=text(data,'pharmacy_note',500); obj.status='dispensed'
        elif action=='cancel' and ctx.role=='beneficiary' and obj.status=='submitted': obj.status='cancelled'
        else: raise ValidationError('Invalid prescription action or status.')
        obj.save(); notice(obj.beneficiary if ctx.role=='pharmacy' else obj.pharmacy,f'Prescription {obj.pk}: {obj.status}')
    audit(ctx,'pharmacy.'+action,obj)

def download(ctx,pk):
    p=get(rows(ctx),pk)
    return bytes(p.document),p.document_type,'prescription'
