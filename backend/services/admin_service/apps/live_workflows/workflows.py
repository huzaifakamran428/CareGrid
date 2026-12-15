from django.db import transaction
from mobile_api.workflow_common import *
from mobile_api.models import SupportComplaint
from .models import WorkflowAudit

def load(ctx):
    require(ctx,'admin')
    rows=[]
    for r in SupportComplaint.objects.order_by('-created_at')[:100]:
        actions=[] if r.status=='resolved' else [form('respond','Respond and update',[field('status','Status','select',options=[{'value':v,'label':v.replace('_',' ').title()} for v in ('in_progress','resolved')]),field('admin_response','Response')])]
        rows.append(record(r,r.subject,{'Category':r.category,'Description':r.description,'Status':r.status,'Response':r.admin_response,'Reference':r.reference},actions))
    return page('Complaint resolution',[],rows)

@transaction.atomic
def perform(ctx,action,pk,data,files):
    require(ctx,'admin',write=True)
    if action!='respond': raise ValidationError('Unknown action.')
    r=get(SupportComplaint.objects.all(),pk,True)
    if r.status=='resolved': raise ValidationError('Complaint already resolved.')
    status=serializers.ChoiceField(choices=['in_progress','resolved']).run_validation(data.get('status',serializers.empty))
    r.status=status; r.admin_response=text(data,'admin_response',2000); r.save(update_fields=['status','admin_response'])
    notice(r.user,'Your support complaint has been updated.')
    audit(ctx,'complaint.respond',r)
