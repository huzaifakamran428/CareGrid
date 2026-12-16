from django.db import transaction
from mobile_api.workflow_common import *
from .models import Notice

def load(ctx):
    return page('Notifications',[],[record(n,n.text,{'Status':'Read' if n.read else 'Unread','Date':n.created_at},[] if n.read else [form('read','Mark as read')]) for n in Notice.objects.filter(recipient=ctx.user).order_by('-created_at')[:100]])

@transaction.atomic
def perform(ctx,action,pk,data,files):
    if action!='read': raise ValidationError('Unknown action.')
    obj=get(Notice.objects.filter(recipient=ctx.user),pk,True)
    obj.read=True; obj.save(update_fields=['read'])
