from django.db import transaction
from rest_framework.exceptions import ValidationError
from mobile_api.workflow_common import *
from .models import Donation

def rows(ctx):
    require(ctx,'sponsor','ngo','admin')
    qs=Donation.objects.select_related('ngo','sponsor')
    if ctx.role=='admin': return qs
    qs=qs.filter(ngo=ctx.ngo)
    return qs.filter(sponsor=ctx.user) if ctx.role=='sponsor' else qs

def load(ctx):
    forms=[form('pledge','Record a donation pledge',[field('category','Welfare category'),field('amount','Amount (PKR)','number'),field('note','Note',required=False)])] if ctx.role=='sponsor' else []
    items=[]
    for d in rows(ctx).order_by('-created_at')[:100]:
        actions=[]
        if d.status=='pledged':
            if ctx.role=='ngo' and ctx.can_manage: actions=[form('acknowledge','Acknowledge pledge'),form('reject','Decline pledge')]
            if ctx.role=='sponsor': actions=[form('cancel','Cancel pledge')]
        items.append(record(d,d.category,{'NGO':d.ngo.full_name,'Amount (PKR)':d.amount,'Status':d.status,'Pledge reference':d.receipt,'Note':d.note,'Date':d.created_at},actions))
    return page('Donations and funds',forms,items,'Pledges and acknowledgements only. No money is transferred or verified by this application.')

@transaction.atomic
def perform(ctx,action,pk,data,files):
    require(ctx,'sponsor','ngo',write=True)
    if action=='pledge':
        require(ctx,'sponsor',write=True)
        obj=Donation.objects.create(sponsor=ctx.user,ngo=ctx.ngo,category=text(data,'category',60),amount=money(data,'amount',True),note=text(data,'note',500,False))
        notice(ctx.ngo.user,'A sponsor submitted a new donation pledge.')
    else:
        obj=get(rows(ctx).select_related(None),pk,True)
        if obj.status!='pledged': raise ValidationError('Pledge already closed.')
        if ctx.role=='ngo' and action in ('acknowledge','reject'):
            obj.status='acknowledged' if action=='acknowledge' else 'declined'; notice(obj.sponsor,'Donation pledge '+obj.status)
        elif ctx.role=='sponsor' and action=='cancel': obj.status='cancelled'
        else: raise ValidationError('Invalid donation action.')
        obj.save(update_fields=['status'])
    audit(ctx,'donation.'+action,obj)
