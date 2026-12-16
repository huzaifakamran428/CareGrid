from mobile_api.workflow_common import *
from .models import AssistantMessage
from django.db import transaction

FAQ={
    'digital id':'Your NGO administrator manages Digital ID issuance and blocking. Check the Digital ID tab for your current status.',
    'booking':'Open Laboratory and appointments to request an available diagnostic slot. The laboratory reviews the request.',
    'prescription':'Open Prescriptions and pharmacy, select an approved provider and upload a prescription. The provider reviews it.',
    'donation':'Donation records in CareGrid are pledges only. There is no integrated payment gateway.',
    'complaint':'Open Complaints and support to submit a concern and check the reviewer response.',
    'membership':'Contact Membership Admin for membership access and renewal.',
    'food':'Restaurants list surplus food. NGO administrators request and confirm collections.'
}
def load(ctx):
    return page('CareGrid help',[form('ask','Ask a question',[field('question','Question')])],[record(r,r.question,{'Answer':r.answer,'Date':r.created_at}) for r in AssistantMessage.objects.filter(user=ctx.user).order_by('-created_at')[:100]],'Rule-based application help, not a clinical or AI diagnosis service.')

@transaction.atomic
def perform(ctx,action,pk,data,files):
    if action!='ask': raise ValidationError('Unknown action.')
    question=text(data,'question',500)
    answer=next((v for k,v in FAQ.items() if k in question.lower()),'Please contact your NGO or CareGrid support. I can help with Digital ID, booking, prescriptions, donations, complaints, membership and food.')
    AssistantMessage.objects.create(user=ctx.user,question=question,answer=answer)
