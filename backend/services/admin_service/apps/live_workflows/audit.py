from mobile_api.workflow_common import *
from .models import WorkflowAudit

def load(ctx):
    require(ctx,'admin','ngo')
    qs=WorkflowAudit.objects.select_related('actor','ngo')
    if ctx.role=='ngo': qs=qs.filter(ngo=ctx.ngo)
    return page('Activity history',[],[record(r,r.action,{'Record':r.record,'Actor':r.actor.get_username(),'Date':r.created_at}) for r in qs.order_by('-created_at')[:100]])

def perform(ctx,action,pk,data,files):
    raise PermissionDenied('Read-only audit history.')
