"""NGO-scoped participant registration using the existing approval workflow."""
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from mobile_api.workflow_common import *
from mobile_api.registration import submit_application, decide, REQUIRED, LABELS

PROVIDERS = {"restaurant": "Restaurant", "pharmacy": "Pharmacy", "lab": "Laboratory"}
ROLES = ("sponsor", *PROVIDERS)


def partner_records(ngo, roles):
    return Application.objects.filter(
        requested_ngo=ngo, role__in=roles
    ).select_related("user").order_by("-created_at", "pk")


def registration_fields(role):
    return [
        field("full_name", "Name"), field("email", "Email", "email"),
        field("phone", "Phone"), field("address", "Address"),
        field("password", "Initial password", "password"),
        field("confirm_password", "Repeat initial password", "password"),
        *[field(key, LABELS[key], "file") for key in REQUIRED[role]],
    ]


def load(ctx):
    require(ctx,'ngo')
    forms = [
        form("register_" + role, "Register " + role.title(), registration_fields(role))
        for role in ROLES
    ]
    rows=[]
    for app in partner_records(ctx.ngo, ROLES)[:200]:
        actions=[form('approve','Approve'),form('reject','Reject',[field('reason','Reason')])] if ctx.can_manage and app.status=='pending' else []
        rows.append(record(app,app.full_name,{'Role':app.role,'Status':app.status,'Email':app.user.email,'Phone':app.phone,'Decision':app.decision_reason},actions))
    description = ("Sponsors you add are registered immediately. Providers require review."
                   if ctx.can_manage else "Your NGO Admin reviews sponsor and provider applications.")
    return page("Sponsor and provider records", forms, rows, description)

@transaction.atomic
def perform(ctx,action,pk,data,files):
    require(ctx,'ngo')
    if action.startswith('register_') and action[9:] in ROLES:
        role=action[9:]
        if data.get('password')!=data.get('confirm_password'):
            raise ValidationError({'password':'Passwords do not match.'})
        payload={key:data.get(key,'') for key in ('full_name','email','phone','address','password')}
        payload.update(role=role,ngo_reference=str(ctx.ngo.pk))
        app=submit_application(payload,files)
        # Use the authenticated NGO context, never a status or actor supplied by the form.
        if role == "sponsor" and ctx.can_manage:
            try:
                app = decide(app.pk, ctx.user, "approve")
            except PermissionError as exc:
                raise PermissionDenied(str(exc)) from exc
            except DjangoValidationError as exc:
                raise ValidationError(exc.messages) from exc
        audit(ctx,'participant.register',app)
        return app
    require(ctx, 'ngo', write=True)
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
