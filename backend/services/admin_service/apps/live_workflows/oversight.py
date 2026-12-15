"""Non-mutating account overview; account restrictions remain with authorized NGO/Membership administrators."""
from mobile_api.workflow_common import *

def load(ctx):
    require(ctx,'admin')
    rows=[]
    for app in Application.objects.select_related('user','requested_ngo').order_by('-created_at')[:200]:
        rows.append(record(app,app.full_name,{'Role':app.role,'Email':app.user.email,'Application':app.status,'Account active':app.user.is_active,'NGO':app.requested_ngo.full_name if app.requested_ngo else ''}))
    return page('Account oversight',[],rows,'Latest local portal registrations. NGO account restrictions and Digital IDs are managed by their authorized operators.')

def perform(ctx,action,pk,data,files):
    raise PermissionDenied('Account oversight is read-only.')
