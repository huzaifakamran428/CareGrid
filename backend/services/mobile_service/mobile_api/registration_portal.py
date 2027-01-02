from django.conf import settings
from django.contrib import messages
from django.contrib.auth import authenticate, get_user_model, login, logout
from django.core.cache import cache
from django.core.exceptions import ValidationError
from .email_delivery import account_greeting_name, send_verification_code
from django.db import transaction
from django.db.models import Prefetch
from django.http import HttpResponse, HttpResponseForbidden, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.debug import sensitive_post_parameters
from django.views.decorators.http import require_POST, require_http_methods
from rest_framework.exceptions import ValidationError as APIValidationError
from .models import RegistrationApplication as Application, RegistrationDocument as Document, Beneficiary, NgoAdministrator, NgoActivity, NgoWorkspaceRecord
from .registration import submit_application, submit_self_registration, decide, REQUIRED, OPTIONAL, LABELS, membership_admin, can_review, change_membership, register_ngo_beneficiary, ngo_for_user, provision_ngo_admin, manage_ngo_beneficiary, update_ngo_admin, eligible_ngos
from .portal import is_system_admin, mark_workspace
from .roles import mobile_only_role, mobile_security_allowed, MOBILE_ONLY_MESSAGE
from .ngo_sections import TITLES, SERVICE_TASKS, section_data

def context():
    from .security_portal import google_configured
    return {"google_configured":google_configured(),"roles":Application.ROLES,"document_labels":LABELS,"required_documents":REQUIRED,"optional_documents":OPTIONAL,"form_values":{},"signup_ngos":eligible_ngos()}

def signup_errors(detail):
    def flatten(value):
        if isinstance(value, dict):
            return [f"{key}: {item}" for key, child in value.items() for item in flatten(child)]
        if isinstance(value, (list, tuple)):
            return [item for child in value for item in flatten(child)]
        return [str(value)]
    return flatten(detail)

def destination(user):
    if is_system_admin(user):
        return "live_workflows"
    if membership_admin(user):
        return "registration_reviews"
    if mobile_only_role(user):
        return None
    app = ngo_for_user(user) or Application.objects.filter(user=user).first()
    if app and not (app.role == "ngo" and app.status == "approved" and not app.membership_active):
        return "registration_account"
    return None

@sensitive_post_parameters()
@never_cache
@require_http_methods(["GET","POST"])
def gateway(request, security_only=False):
    template = "security/mobile_login.html" if security_only else "registration/gateway.html"
    def allowed(user):
        return mobile_security_allowed(user) if security_only else bool(destination(user))
    def page(ctx, status=200):
        response = render(request, template, ctx, status=status)
        if security_only:
            from .password_recovery import private_page
            return private_page(response)
        return response

    ajax_signup = request.method == "POST" and request.headers.get("X-CareGrid-Signup") == "1"
    if request.user.is_authenticated:
        if ajax_signup:
            return JsonResponse({"errors":["You are already signed in. Sign out in another tab before creating a new account."]}, status=409)
        if security_only:
            if request.session.get("cg_mobile_security_only") and mobile_security_allowed(request.user):
                return redirect("security_preferences")
            if destination(request.user):
                return redirect("security_preferences")
            logout(request)
        elif mobile_only_role(request.user):
            logout(request)
            messages.error(request,MOBILE_ONLY_MESSAGE)
        else:
            target=destination(request.user)
            if target:
                return redirect(target)
    ctx=context()
    if request.method=="GET":
        ctx["signup"] = not security_only and request.GET.get("signup") == "1"
        if ctx["signup"] and request.GET.get("role") == "sponsor":
            ctx["form_values"]["role"] = "sponsor"
        return page(ctx)
    action=request.POST.get("action","login")
    if security_only and action not in ("login","verify"):
        return page(ctx,400)
    if ajax_signup and action != "signup":
        return JsonResponse({"errors":["Invalid signup request."]}, status=400)
    key="cg-registration-web:"+("signup:" if action=="signup" else "signin:")+request.META.get("REMOTE_ADDR","unknown")
    attempts=cache.get(key,0)
    if attempts>=12:
        if ajax_signup:
            return JsonResponse({"errors":["Too many attempts. Try again in one minute."]}, status=429)
        messages.error(request,"Too many attempts. Try again in one minute.")
        return page(ctx,429)
    cache.set(key,attempts+1,60)
    if action=="signup":
        ctx["signup"]=True
        ctx["form_values"] = {key: request.POST.get(key, "") for key in ("role","full_name","email","phone","address","cnic","ngo_reference")}
        if request.POST.get("password") != request.POST.get("confirm_password"):
            ctx["errors"] = ["Passwords do not match."]
        else:
            try:
                app=submit_self_registration(request.POST, request.FILES)
                ctx["reference"]=str(app.pk)
                ctx["signup"]=False
                message = (("Registration received. Please use the CareGrid mobile app "
                            "to sign in after approval." if app.status != "approved" else
                            ("Sponsor registered. Sign in using the CareGrid mobile app." if app.role == "sponsor" else "Registration complete. Sign in using the CareGrid mobile app."))
                           if app.role in ("beneficiary","restaurant","sponsor") else
                           "Application received. Sign in to track its review status.")
                if ajax_signup:
                    return JsonResponse({"reference": str(app.pk), "status": app.status, "message": message}, status=201)
                messages.success(request, message)
            except APIValidationError as exc:
                ctx["errors"]=signup_errors(exc.detail)
        if ajax_signup:
            return JsonResponse({"errors":ctx.get("errors",["Unable to validate the application."])}, status=400)
        return page(ctx)
    if action=="verify":
        from .account_security import verify_challenge, SecurityError
        raw = request.session.get("cg_registration_challenge")
        scope = "mobile-security" if security_only else "web"
        if request.session.get("cg_registration_scope") != scope:
            messages.error(request,"Sign in again to request a fresh code.")
            return page(ctx,401)
        try:
            with transaction.atomic():
                user = verify_challenge(raw, request.POST.get("code",""),
                                        allowed=allowed)
                if user:
                    return complete_sign_in(request,user,security_only=security_only)
        except SecurityError as exc:
            messages.error(request,str(exc))
            ctx.update(verify=True, method=request.session.get("cg_registration_method","email"))
            return page(ctx,exc.status)
        ctx.update(verify=True, method=request.session.get("cg_registration_method","email"))
        messages.error(request,"Invalid or expired code. Return to sign in to request another.")
        return page(ctx,401)
    identifier=request.POST.get("username","").strip()[:150]
    password=request.POST.get("password","")[:256]
    email_identifier = "@" in identifier
    if email_identifier:
        identifier=identifier.lower()
        matches=list(get_user_model().objects.filter(email__iexact=identifier)[:2])
        if len(matches)==1:
            identifier=matches[0].get_username()
    user=authenticate(request,username=identifier,password=password)
    if user is not None and not security_only and mobile_only_role(user):
        request.session.pop("cg_registration_challenge",None)
        request.session.pop("cg_registration_method",None)
        request.session.pop("cg_registration_scope",None)
        messages.error(request,MOBILE_ONLY_MESSAGE)
        return page(ctx,403)
    if not security_only and user is not None and not destination(user) and ngo_for_user(user) is not None:
        messages.error(request,"NGO membership is suspended, blocked or expired. Contact Membership Admin.")
        return page(ctx,403)
    if user is None or not allowed(user):
        messages.error(request,"Invalid credentials or account unavailable.")
        return page(ctx,401)
    from .account_security import profile
    security = profile(user)
    if not security_only and is_system_admin(user) and not email_identifier and not (security and (security.verified_at or security.totp_ciphertext)):
        # Existing break-glass system superuser is preserved until email/MFA is enrolled.
        return complete_sign_in(request,user)
    return begin_sign_in(request,user,ctx,security_only=security_only)


# Only fixed section names may cross the authentication boundary.
OFFICER_SECTIONS = frozenset({"food", "notifications", "eligibility", "planner", "subsidies"})


def complete_sign_in(request,user,*,security_only=False):
    from .account_security import profile, SecurityError
    target = "security_preferences" if security_only and mobile_security_allowed(user) else (destination(user) if not security_only else None)
    if not target:
        raise SecurityError("Account unavailable.",403)
    login(request,user,backend="django.contrib.auth.backends.ModelBackend")
    request.session.pop("cg_mobile_security_only",None)
    if security_only:
        request.session["cg_mobile_security_only"] = True
    request.session.pop("cg_registration_challenge",None)
    request.session.pop("cg_registration_method",None)
    request.session.pop("cg_registration_scope",None)
    request.session.set_expiry(900 if security_only else 43200)
    security = profile(user)
    request.session["cg_security_version"] = security.version if security else 0
    if is_system_admin(user):
        mark_workspace(request)
    app = ngo_for_user(user)
    section = request.session.pop("cg_officer_section", None)
    if app:
        request.session["cg_membership_version"] = app.membership_access_version
        if target == "registration_account" and app.full_access and section in OFFICER_SECTIONS:
            if section not in {"eligibility", "planner"} or NgoAdministrator.objects.filter(ngo=app, user=user).exists():
                return redirect(reverse(target) + "?section=" + section)
    return redirect(target)


def begin_sign_in(request,user,ctx=None,google_sub=None,*,security_only=False):
    from .account_security import issue_challenge, SecurityError
    ctx = ctx if ctx is not None else context()
    template = "security/mobile_login.html" if security_only else "registration/gateway.html"
    def page(status=200):
        response = render(request,template,ctx,status=status)
        if security_only:
            from .password_recovery import private_page
            return private_page(response)
        return response
    request.session.pop("cg_registration_challenge",None)
    request.session.pop("cg_registration_scope",None)
    try:
        challenge = issue_challenge(user, sender=send_verification_code,google_sub=google_sub)
    except SecurityError as exc:
        messages.error(request,str(exc))
        return page(exc.status)
    request.session["cg_registration_challenge"] = str(challenge.pk)
    request.session["cg_registration_method"] = challenge.method
    request.session["cg_registration_scope"] = "mobile-security" if security_only else "web"
    if challenge.method == "email":
        if settings.EMAIL_BACKEND == "django.core.mail.backends.console.EmailBackend":
            messages.success(request,"Local test mode: check the Django terminal for your verification code.")
        else:
            messages.success(request,"Verification code sent to your registered email. Check your inbox and spam folder.")
    ctx.update(verify=True,method=challenge.method)
    return page()

@never_cache
def account(request):
    if not request.user.is_authenticated:
        section = request.GET.get("section")
        request.session.pop("cg_officer_section", None)
        if section in OFFICER_SECTIONS:
            request.session["cg_officer_section"] = section
        return redirect("web_login")
    if is_system_admin(request.user):
        return HttpResponseForbidden("Use an NGO Admin or Membership Admin account.")
    membership=membership_admin(request.user)
    app=ngo_for_user(request.user) or Application.objects.filter(user=request.user).first()
    if not request.user.is_active or not (membership or app):
        return HttpResponseForbidden()
    if membership:
        return redirect("registration_reviews")
    if app.role == "beneficiary" and Beneficiary.objects.filter(user=request.user,account_status="blocked").exists():
        logout(request)
        messages.error(request,"Beneficiary account access is blocked.")
        return redirect("web_login")
    if app.role == "ngo" and (request.session.get("cg_membership_version",0) != app.membership_access_version or (app.status == "approved" and not app.membership_active)):
        logout(request)
        messages.error(request,"NGO membership is unavailable or your session was revoked. Contact Membership Admin.")
        return redirect("web_login")
    if app.role == "ngo" and app.membership_active:
        return ngo_dashboard(request,app)
    return render(request,"registration/account.html",{"application":app,"membership":membership,"signup_ngos":eligible_ngos(app.role) if app.role != "ngo" and app.status=="pending" and not app.requested_ngo_id else []})

MODULES = {key: title for key, title, _, _ in SERVICE_TASKS}
PREMIUM = set(TITLES) | {"operations", "digital-ids", "eligibility", "planner", "subsidies"}


def ngo_dashboard(request,app,errors=None,form_values=None,status=200,*,partner_role=None):
    records=Beneficiary.objects.filter(ngo_reference=str(app.pk)).select_related("user").order_by("full_name")
    section=request.GET.get("section","overview")
    if partner_role:
        section = "sponsors" if partner_role == "sponsor" else "providers"
    elif errors:
        section="register"
    is_ngo_admin=NgoAdministrator.objects.filter(ngo=app,user=request.user).exists()
    if section in (PREMIUM|{"register","applications"}) and not app.full_access:
        return HttpResponseForbidden("Full access requires the first five trial days or an active annual license.")
    if section in ("operations","applications","eligibility","planner") and not is_ngo_admin:
        return HttpResponseForbidden("NGO administrator required.")
    if section not in ({"overview","register","beneficiaries","license","applications"}|PREMIUM):
        section="overview"
    query=request.GET.get("q","").strip()[:150] if section in ("beneficiaries","digital-ids") else ""
    if query:
        from django.db.models import Q
        shown=records.filter(Q(full_name__icontains=query)|Q(user__email__icontains=query)|Q(cnic__icontains=query)|Q(digital_id__icontains=query))
    else:
        shown=records
    if section=="digital-ids":
        shown=list(shown)
        today=timezone.localdate()
        for person in shown:
            person.display_card_status=person.get_card_status_display()
            if not person.digital_id or not person.issued_at:
                person.display_card_status="Not issued"
            elif person.card_status=="active" and person.expires_at and person.expires_at<today:
                person.display_card_status="Expired"
    if section=="digital-ids":
        from .subsidy_portal import attach_card_subsidies
        shown=attach_card_subsidies(app, shown)
    module_records=NgoWorkspaceRecord.objects.filter(ngo=app).exclude(state="archived")
    task_data = section_data(request, app, section, is_ngo_admin, partner_role)
    task_data["aid_enabled"] = True
    if section == "subsidies":
        from .subsidy_portal import section_context
        task_data.update(section_context(request, app))
    if section == "overview" and is_ngo_admin and app.full_access:
        from .eligibility import cases
        task_data["pending_reviews"] = sum(c.status != "Confirmed" for c in cases(app, records).values())
    if section in ("eligibility", "planner"):
        from .aid_portal import section_context
        task_data.update(section_context(app, section))
    template="ngo/admin_dashboard.html" if is_ngo_admin else "ngo/owner_dashboard.html"
    applications = Application.objects.none()
    if is_ngo_admin and section == "applications":
        # Completed sponsor records are available from the sponsor directory.
        applications = (
            Application.objects.filter(requested_ngo=app).exclude(role="ngo")
            .exclude(role="sponsor", status__in=("approved", "rejected"))
            .select_related("user", "reviewed_by")
            .prefetch_related(Prefetch("documents", queryset=Document.objects.defer("content")))
            .order_by("-created_at")
        )
    return render(request,template,{"participant_applications":applications,"module_title":MODULES.get(section,""),"module_records":module_records.filter(kind=section) if section in MODULES else [],**task_data,"application":app,"beneficiaries":shown if section in ("beneficiaries","digital-ids","operations") else records[:5],"is_ngo_admin":is_ngo_admin,"ngo_activities":NgoActivity.objects.filter(ngo=app).select_related("actor")[:50] if section=="operations" else [],"beneficiary_count":records.count(),"active_count":records.filter(account_status="active").count(),"card_count":records.filter(card_status="active",digital_id__isnull=False).exclude(digital_id="").count(),"errors":errors or [],"form_values":form_values or {},"can_register":app.full_access and (app.membership_plan=="annual" or app.beneficiary_slots_left>0),"section":section,"search_query":query},status=status)

@never_cache
@require_POST
def ngo_workspace_action(request):
    from decimal import Decimal, InvalidOperation
    from django.conf import settings
    from django.urls import reverse
    if settings.CAREGRID_SHARED_CORE or not request.user.is_authenticated:
        return HttpResponseForbidden()
    kind=request.POST.get("kind","")
    if kind not in MODULES:
        return HttpResponseForbidden()
    with transaction.atomic():
        link=NgoAdministrator.objects.filter(user=request.user).first()
        if not link or not request.user.is_active or request.user.is_staff or request.user.is_superuser:
            return HttpResponseForbidden()
        app=Application.objects.select_for_update().get(pk=link.ngo_id)
        if not NgoAdministrator.objects.filter(ngo=app,user=request.user).exists() or not app.full_access or request.session.get("cg_membership_version",0)!=app.membership_access_version:
            return HttpResponseForbidden()
        action=request.POST.get("action","")
        try:
            if action in ("create","edit"):
                title=request.POST.get("title","").strip()
                details=request.POST.get("details","").strip()
                if not title or len(title)>200 or len(details)>1000:
                    raise ValidationError("Enter a title (1–200 characters) and details (up to 1000 characters).")
                amount=None
                if kind=="funds":
                    try:
                        amount=Decimal(request.POST.get("amount",""))
                        if not amount.is_finite() or amount<0 or amount>Decimal("9999999999.99") or amount.as_tuple().exponent < -2:
                            raise InvalidOperation()
                    except (InvalidOperation,ValueError):
                        raise ValidationError("Enter a valid non-negative PKR amount with up to two decimal places.")
                if action=="create":
                    record=NgoWorkspaceRecord.objects.create(ngo=app,kind=kind,title=title,details=details,amount=amount)
                else:
                    record=get_object_or_404(NgoWorkspaceRecord.objects.select_for_update(),pk=request.POST.get("record_id"),ngo=app,kind=kind)
                    record.title=title
                    record.details=details
                    record.amount=amount
                    record.save()
            elif action in ("complete","archive","reopen"):
                record=get_object_or_404(NgoWorkspaceRecord.objects.select_for_update(),pk=request.POST.get("record_id"),ngo=app,kind=kind)
                record.state={"complete":"completed","archive":"archived","reopen":"open"}[action]
                record.save(update_fields=["state","updated_at"])
            else:
                raise ValidationError("Unknown record action.")
            NgoActivity.objects.create(ngo=app,actor=request.user,action=kind+"_"+action,beneficiary_reference=str(record.pk))
            messages.success(request, "Internal note saved. Use Add sponsor to register an account."
                             if kind == "sponsors" and action == "create" else "Record saved.")
        except ValidationError as exc:
            messages.error(request," ".join(exc.messages))
    return redirect(reverse("registration_account")+"?section="+kind)

@never_cache
@require_POST
def ngo_register_beneficiary(request):
    if not request.user.is_authenticated or request.user.is_staff or request.user.is_superuser:
        return HttpResponseForbidden()
    app=ngo_for_user(request.user)
    if not app or not app.full_access or request.session.get("cg_membership_version",0)!=app.membership_access_version:
        return HttpResponseForbidden("Active NGO membership required.")
    values={key:request.POST.get(key,"") for key in ("full_name","email","phone","address","cnic")}
    try:
        beneficiary=register_ngo_beneficiary(app.pk,request.user,request.POST,request.FILES)
        messages.success(request,"Beneficiary registered. Reference: "+str(beneficiary.pk))
    except PermissionError:
        return HttpResponseForbidden()
    except APIValidationError as exc:
        return ngo_dashboard(request,app,signup_errors(exc.detail),values,400)
    except ValidationError as exc:
        app.refresh_from_db()
        return ngo_dashboard(request,app,exc.messages,values,400)
    return redirect("registration_account")

@never_cache
def ngo_administrators(request):
    if not membership_admin(request.user):
        return HttpResponseForbidden()
    from django.core.paginator import Paginator
    from django.db.models import Q
    query=request.GET.get("q", "").strip()[:150]
    organizations=Application.objects.filter(role="ngo", status="approved").select_related(
        "user", "ngo_administrator__user").order_by("full_name", "pk")
    if query:
        organizations=organizations.filter(Q(full_name__icontains=query) | Q(user__email__icontains=query) |
                                           Q(ngo_administrator__user__email__icontains=query))
    return render(request, "membership/ngo_administrators.html", {
        "organizations":Paginator(organizations, 20).get_page(request.GET.get("page")), "query":query})


@never_cache
def ngo_administrator_detail(request, pk):
    if not membership_admin(request.user):
        return HttpResponseForbidden()
    item=get_object_or_404(Application.objects.select_related("user", "ngo_administrator__user"),
                           pk=pk, role="ngo", status="approved")
    return render(request, "membership/ngo_administrator_detail.html", {"item":item})


@never_cache
@require_POST
def create_ngo_admin(request,pk):
    if not membership_admin(request.user):
        return HttpResponseForbidden()
    get_object_or_404(Application,pk=pk,role="ngo",status="approved")
    try:
        provision_ngo_admin(pk,request.user,request.POST.get("email",""),request.POST.get("password",""),request.POST.get("confirm_password",""))
        messages.success(request,"NGO administrator created. Sign in with the assigned credentials.")
    except PermissionError:
        return HttpResponseForbidden()
    except ValidationError as exc:
        messages.error(request," ".join(exc.messages))
    return redirect("ngo_administrator_detail", pk=pk)

@never_cache
@require_POST
def manage_ngo_admin(request,pk):
    if not membership_admin(request.user):
        return HttpResponseForbidden()
    get_object_or_404(Application,pk=pk,role="ngo",status="approved")
    try:
        update_ngo_admin(pk,request.user,request.POST.get("action",""),request.POST.get("email",""),request.POST.get("password",""),request.POST.get("confirm_password",""))
        messages.success(request,"NGO administrator updated. Existing sign-in sessions have been revoked.")
    except PermissionError:
        return HttpResponseForbidden()
    except ValidationError as exc:
        messages.error(request," ".join(exc.messages))
    return redirect("ngo_administrator_detail", pk=pk)

@never_cache
@require_POST
def ngo_beneficiary_action(request,pk):
    app=ngo_for_user(request.user)
    if not app:
        return HttpResponseForbidden()
    try:
        manage_ngo_beneficiary(app.pk,request.user,pk,request.POST.get("action",""),request.session.get("cg_membership_version",0))
        messages.success(request,"Beneficiary record updated.")
    except PermissionError:
        return HttpResponseForbidden()
    except Beneficiary.DoesNotExist:
        from django.http import Http404
        raise Http404()
    except ValidationError as exc:
        messages.error(request," ".join(exc.messages))
    from django.urls import reverse
    return redirect(reverse("registration_account")+"?section="+("digital-ids" if request.POST.get("return_section")=="digital-ids" else "operations"))

@never_cache
def reviews(request):
    member = membership_admin(request.user)
    if not member:
        ngo = ngo_for_user(request.user)
        if not ngo or not ngo.full_access or not NgoAdministrator.objects.filter(ngo=ngo,user=request.user).exists() or request.session.get("cg_membership_version",0)!=ngo.membership_access_version:
            return HttpResponseForbidden("NGO administrator access required.")
        from django.urls import reverse
        return redirect(reverse("registration_account")+"?section=applications")
    apps=Application.objects.filter(role="ngo").select_related("user","reviewed_by").prefetch_related(
        __import__("django.db.models",fromlist=["Prefetch"]).Prefetch("documents",queryset=Document.objects.defer("content"))).order_by("-created_at")
    items=list(apps)
    return render(request,"membership/live_dashboard.html",{"applications":[a for a in items if a.status != "approved"],"memberships":[a for a in items if a.status == "approved"],"pending_count":sum(a.status=="pending" for a in items),"active_count":sum(a.membership_active for a in items),"restricted_count":sum(a.status=="approved" and a.membership_restriction!="active" for a in items),"mobile_backend_connected":True})

@never_cache
@require_POST
def register_ngo(request):
    if not membership_admin(request.user):
        return HttpResponseForbidden()
    data=request.POST.copy()
    data["role"]="ngo"
    try:
        if data.get("password") != data.get("confirm_password"):
            raise ValidationError("Passwords do not match.")
        with transaction.atomic():
            app=submit_application(data,request.FILES)
            decide(app.pk,request.user,"approve")
        messages.success(request,"NGO registered. Its one-month trial has started, with five days of full access.")
    except APIValidationError as exc:
        messages.error(request,"; ".join(signup_errors(exc.detail)))
    except ValidationError as exc:
        messages.error(request," ".join(exc.messages))
    return redirect("registration_reviews")

@never_cache
@require_POST
def membership_action(request,pk):
    if not membership_admin(request.user):
        return HttpResponseForbidden()
    get_object_or_404(Application,pk=pk,role="ngo")
    try:
        change_membership(pk,request.user,request.POST.get("action",""),request.POST.get("expires_on",""),request.POST.get("reason",""))
        messages.success(request,"License expiry updated." if request.POST.get("action")=="edit_expiry" else "Membership updated.")
    except PermissionError:
        return HttpResponseForbidden()
    except ValidationError as exc:
        messages.error(request," ".join(exc.messages))
    return redirect("registration_reviews")

@never_cache
@require_POST
def review(request,pk):
    app = get_object_or_404(Application,pk=pk)
    if not can_review(request.user, app) or (app.requested_ngo_id and request.session.get("cg_membership_version",0)!=app.requested_ngo.membership_access_version):
        return HttpResponseForbidden()
    try:
        result = decide(pk,request.user,request.POST.get("decision",""),request.POST.get("reason",""),
               request.POST.get("ngo_name",""),request.POST.get("ngo_reference",""))
        messages.success(request,"Application decision saved.")
        if result.role == "sponsor":
            from django.urls import reverse
            return redirect(reverse("registration_account") + "?section=sponsors&status=" + result.status)
    except PermissionError:
        return HttpResponseForbidden()
    except ValidationError as exc:
        messages.error(request," ".join(exc.messages))
    return redirect("registration_reviews")

@never_cache
def document(request,pk):
    doc=get_object_or_404(Document.objects.select_related("application","application__requested_ngo"),pk=pk)
    if not can_review(request.user, doc.application) or (doc.application.requested_ngo_id and request.session.get("cg_membership_version",0)!=doc.application.requested_ngo.membership_access_version):
        return HttpResponseForbidden()
    response=HttpResponse(bytes(doc.content),content_type="application/octet-stream")
    response["Content-Disposition"]='attachment; filename="'+doc.filename+'"'
    response["X-Content-Type-Options"]="nosniff"
    response["Content-Security-Policy"]="sandbox; default-src 'none'"
    return response

@never_cache
@require_POST
def select_ngo(request):
    if not request.user.is_authenticated or not request.user.is_active or request.user.is_staff:
        return HttpResponseForbidden()
    with transaction.atomic():
        app=get_object_or_404(Application.objects.select_for_update(),user=request.user,status="pending",requested_ngo__isnull=True)
        if app.role=="ngo":
            return HttpResponseForbidden()
        try:
            ngo=eligible_ngos(app.role).filter(pk=request.POST.get("ngo_reference")).first()
        except (ValidationError,ValueError):
            ngo=None
        if not ngo:
            messages.error(request,"Select an eligible registered NGO.")
        else:
            app.requested_ngo=ngo
            app.save(update_fields=["requested_ngo"])
            messages.success(request,"Application sent to your selected NGO.")
    return redirect("registration_account")

@never_cache
@require_http_methods(["GET","POST"])
def ngo_beneficiary_photo(request,pk):
    from django.http import Http404
    from django.urls import reverse
    from .photos import authorized, current_photo, replace_photo
    ngo=ngo_for_user(request.user)
    version=request.session.get("cg_membership_version",0)
    if not ngo or not authorized(ngo,request.user,version):
        return HttpResponseForbidden("Full access requires the first five trial days or an active annual license.")
    beneficiary=get_object_or_404(Beneficiary,pk=pk,ngo_reference=str(ngo.pk))
    if request.method=="POST":
        try:
            if list(request.FILES.keys())!=["photo"] or len(request.FILES.getlist("photo"))!=1:
                raise ValidationError("Choose exactly one photograph.")
            changed = replace_photo(ngo.pk,request.user,version,beneficiary.pk,request.FILES["photo"])
            messages.success(request, "Beneficiary photograph updated. Digital ID number and card status are unchanged; the changed identity evidence requires review."
                if changed else "The photograph is unchanged. Existing eligibility and Digital ID are preserved.")
        except PermissionError:
            return HttpResponseForbidden()
        except Beneficiary.DoesNotExist:
            raise Http404()
        except ValidationError as exc:
            messages.error(request," ".join(exc.messages))
        return redirect(reverse("registration_account")+"?section=digital-ids")
    try:
        data=current_photo(beneficiary,ngo)
    except ValidationError:
        data=None
    if not data:
        raise Http404()
    response=HttpResponse(data,content_type="image/jpeg")
    response["X-Content-Type-Options"]="nosniff"
    response["Content-Security-Policy"]="default-src 'none'; sandbox"
    response["Cross-Origin-Resource-Policy"]="same-origin"
    response["Content-Disposition"]='inline; filename="beneficiary-photo.jpg"'
    return response

@never_cache
@require_POST
def ngo_beneficiary_edit(request,pk):
    from django.http import Http404
    from django.urls import reverse
    from .photos import authorized
    from .beneficiary_edit import BeneficiaryEditForm, update_beneficiary
    ngo=ngo_for_user(request.user)
    version=request.session.get("cg_membership_version",0)
    if not ngo or not authorized(ngo,request.user,version):
        return HttpResponseForbidden("Full access requires the first five trial days or an active annual license.")
    get_object_or_404(Beneficiary,pk=pk,ngo_reference=str(ngo.pk))
    section="digital-ids" if request.POST.get("return_section")=="digital-ids" else "beneficiaries"
    form=BeneficiaryEditForm(request.POST,request.FILES)
    if set(request.FILES)-{"photo"} or len(request.FILES.getlist("photo"))>1:
        messages.error(request,"Choose at most one photograph.")
    elif not form.is_valid():
        for field,errors in form.errors.items():
            messages.error(request,field+": "+" ".join(errors))
    else:
        try:
            update_beneficiary(ngo.pk,request.user,version,pk,form.cleaned_data)
            messages.success(request,"Beneficiary details saved. The existing Digital ID and original application documents are unchanged.")
        except PermissionError:
            return HttpResponseForbidden()
        except Beneficiary.DoesNotExist:
            raise Http404()
        except ValidationError as exc:
            messages.error(request," ".join(exc.messages))
    return redirect(reverse("registration_account")+"?section="+section)
