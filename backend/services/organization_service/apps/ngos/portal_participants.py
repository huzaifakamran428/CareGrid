"""NGO-scoped participant registration using the existing approval workflow."""
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from mobile_api.workflow_common import *
from mobile_api.registration import submit_application, decide, REQUIRED, LABELS

ROLES=('sponsor','restaurant','pharmacy','lab')

def load(ctx):
    require(ctx,'ngo')
    forms=[]
    if ctx.can_manage:
        for role in ROLES:
            forms.append(form('register_'+role,'Register '+role.title(),[
                field('full_name','Name'),field('email','Email','email'),
                field('phone','Phone'),field('address','Address'),
                field('password','Initial password','password'),
                field('confirm_password','Repeat initial password','password'),
                *[field(k,LABELS[k],'file') for k in REQUIRED[role]]
            ]))
    rows=[]
    for app in Application.objects.filter(requested_ngo=ctx.ngo,role__in=ROLES).order_by('-created_at')[:200]:
        actions=[form('approve','Approve'),form('reject','Reject',[field('reason','Reason')])] if ctx.can_manage and app.status=='pending' else []
        rows.append(record(app,app.full_name,{'Role':app.role,'Status':app.status,'Email':app.user.email,'Phone':app.phone,'Decision':app.decision_reason},actions))
    return page('Sponsor and provider records',forms,rows,'Submit supporting documents, then review applications using your NGO administrator account. Documents are available in the original Participant Applications screen.')

@transaction.atomic
def perform(ctx,action,pk,data,files):
    require(ctx,'ngo',write=True)
    if action.startswith('register_') and action[9:] in ROLES:
        role=action[9:]
        if data.get('password')!=data.get('confirm_password'):
            raise ValidationError({'password':'Passwords do not match.'})
        payload={key:data.get(key,'') for key in ('full_name','email','phone','address','password')}
        payload.update(role=role,ngo_reference=str(ctx.ngo.pk))
        app=submit_application(payload,files)
        audit(ctx,'participant.register',app)
        return
    if action not in ('approve','reject'):
        raise ValidationError('Unknown action.')
    app=get(Application.objects.filter(requested_ngo=ctx.ngo,role__in=ROLES),pk)
    try:
        decide(app.pk,ctx.user,action,reason=text(data,'reason',500,required=False))
    except PermissionError as exc:
        raise PermissionDenied(str(exc)) from exc
    except DjangoValidationError as exc:
        raise ValidationError(exc.messages) from exc
    audit(ctx,'participant.'+action,app)
    notice(app.user,'Your '+app.role+' application was '+('approved.' if action=='approve' else 'rejected.'))
