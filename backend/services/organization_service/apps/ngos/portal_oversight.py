from django.db import transaction
from mobile_api.workflow_common import *
from mobile_api.registration import add_months
from mobile_api.models import MembershipExpiryChange

def load(ctx):
    require(ctx,'admin')
    rows=[]
    for ngo in Application.objects.filter(role='ngo').order_by('full_name')[:100]:
        actions=[form('renew','Activate / renew annual license',[field('reason','Reason')])] if ngo.status=='approved' else []
        rows.append(record(ngo,ngo.full_name,{'Approval':ngo.status,'Plan':ngo.membership_plan,'Restriction':ngo.membership_restriction,'Expires':ngo.membership_expires_on},actions))
    return page('NGO license oversight',[],rows,'Annual renewal extends a valid term by 12 calendar months; it does not override suspension.')

@transaction.atomic
def perform(ctx,action,pk,data,files):
    require(ctx,'admin',write=True)
    if action!='renew': raise ValidationError('Unknown action.')
    ngo=get(Application.objects.filter(role='ngo',status='approved'),pk,True)
    reason=text(data,'reason',500)
    today=timezone.localdate(); old=ngo.membership_expires_on
    ngo.membership_started_on=ngo.membership_started_on or today
    ngo.membership_expires_on=add_months(max(today,old or today),12); ngo.membership_plan='annual'
    ngo.save(update_fields=['membership_started_on','membership_expires_on','membership_plan'])
    MembershipExpiryChange.objects.create(application=ngo,changed_by=ctx.user,old_expiry=old,new_expiry=ngo.membership_expires_on,reason=reason)
    audit(ctx, 'ngo.annual_renewal', ngo, target_ngo=ngo)
