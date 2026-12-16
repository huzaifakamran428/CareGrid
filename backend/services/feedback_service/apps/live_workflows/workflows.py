from django.db import transaction
from rest_framework.exceptions import ValidationError
from mobile_api.workflow_common import *
from .models import ServiceRating, AssistantMessage

def ratings(ctx):
    require(ctx,'beneficiary','lab','pharmacy','ngo','admin')
    qs=ServiceRating.objects.select_related('provider')
    if ctx.role=='admin': return qs
    qs=qs.filter(ngo=ctx.ngo)
    if ctx.role=='beneficiary': return qs.filter(beneficiary=ctx.user)
    if ctx.role in ('lab','pharmacy'): return qs.filter(provider=ctx.user)
    return qs

def load(ctx):
    forms=[form('rate','Rate a completed service',[field('provider','Provider','select',options=choice_options(participants(ctx,'lab','pharmacy'),lambda x:x.full_name)),field('rating','Stars (1–5)','number'),field('comment','Comment',required=False)])] if ctx.role=='beneficiary' else []
    return page('Service feedback',forms,[record(r,r.provider.get_full_name() or r.provider.get_username(),{'Stars':r.rating,'Comment':r.comment,'Date':r.created_at}) for r in ratings(ctx).order_by('-created_at')[:100]])

@transaction.atomic
def perform(ctx,action,pk,data,files):
    require(ctx,'beneficiary',write=True)
    if action!='rate': raise ValidationError('Unknown action.')
    provider=get(participants(ctx,'lab','pharmacy'),data.get('provider'))
    from services.lab_service.apps.live_workflows.models import Booking
    from services.pharmacy_service.apps.live_workflows.models import Prescription
    exists=Booking.objects.filter(beneficiary=ctx.user,test__lab=provider.user,ngo=ctx.ngo,status='completed').exists() or Prescription.objects.filter(beneficiary=ctx.user,pharmacy=provider.user,ngo=ctx.ngo,status='dispensed').exists()
    if not exists: raise ValidationError('Feedback requires a completed service.')
    # Serialize duplicate checks for the same beneficiary.
    get_user_model().objects.select_for_update().get(pk=ctx.user.pk)
    if ServiceRating.objects.filter(beneficiary=ctx.user,provider=provider.user,ngo=ctx.ngo).exists(): raise ValidationError('Feedback already submitted for this provider.')
    obj=ServiceRating.objects.create(beneficiary=ctx.user,provider=provider.user,ngo=ctx.ngo,rating=integer(data,'rating',1,5),comment=text(data,'comment',500,False))
    audit(ctx,'feedback.rate',obj)
