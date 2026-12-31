"""Private Security Preferences and explicit second-factor enrollment."""
import base64
import secrets
from uuid import UUID

import pyotp
from django.conf import settings
from django.contrib.auth import get_user_model, logout
from django.core.mail import send_mail
from django.db import IntegrityError, transaction
from django.shortcuts import redirect, render
from django.utils import timezone
from django.urls import reverse
from django.views.decorators.cache import never_cache
from django.views.decorators.debug import sensitive_post_parameters
from django.views.decorators.http import require_http_methods
from .account_security import (SecurityError, binding, challenge_retry_after, consume_email_proof, decrypt,
    email_address, encrypt, issue_challenge, issue_email_proof, match_totp,
    new_recovery_codes, profile, qr_png, record_email, revoke_challenges,
    verified, verify_challenge, verify_email_proof)
from .password_recovery import private_page
from .models import AccountSecurity, EmailChallenge, NgoAdministrator

def grant_valid(request, user=None):
    user = user or request.user
    grant = request.session.get("cg_security_grant",{})
    return (grant.get("user") == user.pk and grant.get("until",0) > timezone.now().timestamp()
            and grant.get("binding") == binding(user,profile(user)))


def require_grant(request,user=None):
    if not grant_valid(request,user):
        raise SecurityError("Confirm your password and current verification method first.",403)


def clear_grant(request):
    for key in ("cg_security_grant","cg_security_password","cg_security_challenge","cg_totp_pending","cg_email_pending"):
        request.session.pop(key,None)


def password_confirmed(request, user):
    """Password proof is short-lived, session-local and bound to current credentials."""
    proof = request.session.get("cg_security_password", {})
    return bool(proof.get("user") == user.pk and proof.get("until", 0) > timezone.now().timestamp()
                and proof.get("binding") == binding(user, profile(user)))


def active_challenge(request, user):
    if not password_confirmed(request, user):
        return None
    pending = request.session.get("cg_security_challenge", {})
    try:
        key = UUID(str(pending.get("id")))
    except (ValueError, TypeError, AttributeError):
        return None
    return EmailChallenge.objects.filter(
        pk=key, user=user, purpose="security", consumed=False,
        expires_at__gt=timezone.now(), attempts__lt=5,
        binding=request.session["cg_security_password"]["binding"],
    ).first()


def begin_security_challenge(request, user, *, resend=False):
    if not password_confirmed(request, user):
        raise SecurityError("Confirm your password again before requesting a code.", 401)
    # A double submission or browser back/refresh must not invalidate a usable
    # code. Only the explicit resend action rotates it after the cooldown.
    if not resend and active_challenge(request, user):
        return "Enter your current verification code."
    try:
        challenge = issue_challenge(user, purpose="security",
                                    expected_binding=request.session["cg_security_password"]["binding"])
    except SecurityError as exc:
        if exc.status == 429:
            raise SecurityError("A verification request was made recently. Use your current code, or wait to request another.", 429) from exc
        raise
    request.session["cg_security_challenge"] = {"id": str(challenge.pk), "method": challenge.method}
    return ("A new verification code was sent. Use the latest email." if resend and challenge.method == "email"
            else "Enter your current verification code.")


def change_complete(request,user,security):
    security.version += 1
    security.save()
    revoke_challenges(user)
    request.session["cg_security_version"] = security.version
    clear_grant(request)


def notify(recipient,message):
    try:
        send_mail("CareGrid | Account security changed",message,None,[recipient],fail_silently=False)
    except Exception:
        # Never expose or roll back a confirmed change because a notification failed.
        import logging
        logging.getLogger(__name__).warning("Account security change notification failed.")


def google_configured():
    return bool(settings.CAREGRID_GOOGLE_CLIENT_ID and settings.CAREGRID_GOOGLE_CLIENT_SECRET)


@sensitive_post_parameters()
@never_cache
@require_http_methods(["GET","POST"])
def preferences(request):
    from .registration_portal import destination
    from .roles import mobile_security_allowed
    scoped = bool(request.session.get("cg_mobile_security_only"))
    allowed = lambda user: mobile_security_allowed(user) if scoped else bool(destination(user))
    if not request.user.is_authenticated:
        return redirect("mobile_security_login")
    target = "security_preferences" if scoped else destination(request.user)
    if not allowed(request.user) or not target:
        return redirect("web_login")
    user = request.user
    feedback = request.session.pop("cg_security_feedback", {}) if request.method == "GET" else {}
    error, notice = feedback.get("error"), feedback.get("notice")
    recovery = []
    if request.method == "POST":
        action = request.POST.get("action")
        try:
            if action == "reauth":
                password = request.POST.get("password","")
                if len(password) > 256 or not user.check_password(password):
                    clear_grant(request)
                    raise SecurityError("Incorrect password.",401)
                if not password_confirmed(request, user):
                    clear_grant(request)
                    request.session["cg_security_password"] = {
                        "user": user.pk, "until": timezone.now().timestamp() + 600,
                        "binding": binding(user, profile(user)),
                    }
                notice = begin_security_challenge(request, user)
            elif action == "resend":
                notice = begin_security_challenge(request, user, resend=True)
            elif action == "restart":
                clear_grant(request)
                notice = "Security settings are locked. Confirm your identity to continue."
            elif action == "verify":
                pending = active_challenge(request, user)
                if pending is None:
                    raise SecurityError("This verification request expired or was used. Request a new code.", 401)
                confirmed = verify_challenge(pending.pk,request.POST.get("code",""),
                                             purpose="security",expected_user=user,
                                             allowed=allowed)
                if not confirmed:
                    raise SecurityError("Invalid or expired verification code.",401)
                clear_grant(request)
                request.session["cg_security_grant"] = {"user":user.pk,"until":timezone.now().timestamp()+600,
                                                        "binding":binding(confirmed,profile(confirmed))}
                notice = "Security settings unlocked for ten minutes."
            else:
                require_grant(request)
                if action == "setup_totp":
                    if profile(user).totp_ciphertext:
                        raise SecurityError("Authenticator is already enabled. Switch to email first if you need a replacement.")
                    request.session["cg_totp_pending"] = encrypt(pyotp.random_base32())
                elif action == "cancel_totp":
                    request.session.pop("cg_totp_pending",None)
                elif action == "confirm_totp":
                    ciphertext = request.session.get("cg_totp_pending")
                    if not ciphertext:
                        raise SecurityError("Begin authenticator setup first.")
                    counter = match_totp(decrypt(ciphertext),request.POST.get("code",""))
                    if counter is None:
                        # Limit guesses on the enrollment secret, not just login.
                        request.session.pop("cg_totp_pending",None)
                        raise SecurityError("Invalid authenticator code. Start a new setup.")
                    with transaction.atomic():
                        current = get_user_model().objects.select_for_update().get(pk=user.pk)
                        require_grant(request,current)
                        security = AccountSecurity.objects.select_for_update().get(user=current)
                        if security.totp_ciphertext or not verified(current,security):
                            raise SecurityError("Account settings changed. Verify again.")
                        security.totp_ciphertext = ciphertext
                        security.last_counter = counter
                        recovery = new_recovery_codes(security)
                        change_complete(request,current,security)
                    notice = "Authenticator enabled. Save these one-time recovery codes now."
                    notify(user.email,"Your CareGrid authenticator has been enabled. Contact support if this was not you.")
                elif action == "use_email":
                    with transaction.atomic():
                        current = get_user_model().objects.select_for_update().get(pk=user.pk)
                        require_grant(request,current)
                        security = AccountSecurity.objects.select_for_update().get(user=current)
                        if not verified(current,security):
                            raise SecurityError("Verify your registered email before switching.")
                        security.totp_ciphertext = ""
                        security.last_counter = -1
                        security.recovery_digests = []
                        change_complete(request,current,security)
                    notice = "Email verification is now your sign-in method."
                    notify(user.email,"CareGrid sign-in verification was switched to email.")
                elif action == "request_email":
                    new_email = email_address(request.POST.get("email",""))
                    if new_email == user.email.lower():
                        raise SecurityError("Enter a different email address.")
                    challenge = issue_email_proof(new_email)
                    request.session["cg_email_pending"] = {"email":new_email,"id":str(challenge.pk)}
                    notice = "Verification code sent to the new email. The current address is unchanged."
                elif action == "confirm_email":
                    pending = request.session.get("cg_email_pending",{})
                    proof = verify_email_proof(pending.get("id"),request.POST.get("code",""))
                    new_email = pending["email"]
                    old_email = user.email
                    with transaction.atomic():
                        current = get_user_model().objects.select_for_update().get(pk=user.pk)
                        require_grant(request,current)
                        others = get_user_model().objects.exclude(pk=current.pk)
                        if others.filter(email__iexact=new_email).exists() or others.filter(username__iexact=new_email).exists():
                            raise SecurityError("This address is already in use.")
                        consume_email_proof(new_email,proof)
                        if current.username.lower() == old_email.lower():
                            current.username = new_email
                        current.email = new_email
                        current.save(update_fields=["username","email"])
                        security = record_email(current)
                        # A Google account linked to the old address cannot be reused.
                        security.google_sub = None
                        change_complete(request,current,security)
                    user = current
                    notice = "New email verified and linked. Google sign-in must be linked again if desired."
                    notify(old_email,"Your CareGrid email address has changed. Contact support if this was not you.")
                elif action == "unlink_google":
                    with transaction.atomic():
                        current = get_user_model().objects.select_for_update().get(pk=user.pk)
                        require_grant(request,current)
                        security = AccountSecurity.objects.select_for_update().get(user=current)
                        security.google_sub = None
                        change_complete(request,current,security)
                    notice = "Google sign-in disconnected."
                    notify(user.email,"Your linked Google sign-in has been disconnected.")
                else:
                    raise SecurityError("Unknown security action.")
        except (SecurityError, IntegrityError) as exc:
            error = str(exc) if isinstance(exc,SecurityError) else "The email or account is already linked."
        if action in ("reauth", "resend", "verify", "restart"):
            # POST/redirect/GET: refreshing a page never sends another code or
            # consumes another verification attempt.
            request.session["cg_security_feedback"] = {"error": error, "notice": notice}
            return private_page(redirect("security_preferences"))
    security = profile(user)
    unlocked = bool(grant_valid(request,user))
    confirmed_password = not unlocked and password_confirmed(request, user)
    challenge = active_challenge(request, user) if confirmed_password else None
    if not confirmed_password:
        request.session.pop("cg_security_password", None)
        request.session.pop("cg_security_challenge", None)
    retry_after = challenge_retry_after(user, "security") if confirmed_password else 0
    manual_key = qr = None
    if unlocked and request.session.get("cg_totp_pending"):
        try:
            manual_key = decrypt(request.session["cg_totp_pending"])
            qr = base64.b64encode(qr_png(manual_key,user.email)).decode("ascii")
        except SecurityError:
            request.session.pop("cg_totp_pending",None)
            error = "Authenticator setup expired. Start again."
    # Use the real role-specific workspace navigation; a membership-disabled
    # feature is still disabled and security never grants extra role access.
    from .registration import ngo_for_user
    from .ngo_sections import SERVICE_TASKS, INSIGHT_TASKS
    application = ngo_for_user(user) if target == "registration_account" else None
    ngo_sidebar = bool(application and application.membership_active)
    return private_page(render(request,"security/preferences.html",{
        "email":user.email,"email_verified":verified(user,security),
        "totp_enabled":bool(security and security.totp_ciphertext),
        "google_linked":bool(security and security.google_sub),"google_configured":google_configured(),
        "unlocked":unlocked,"challenge":challenge,"password_confirmed":confirmed_password,
        "retry_after":retry_after,"verification_method":"totp" if security and security.totp_ciphertext else "email",
        "email_pending":request.session.get("cg_email_pending") if unlocked else None,
        "manual_key":manual_key,"qr":qr,"recovery":recovery,"error":error,"notice":notice,
        "back_url":reverse(target), "security_workspace":not scoped, "mobile_security_only":scoped,
        "ngo_sidebar":ngo_sidebar, "application":application, "section":"security",
        "is_ngo_admin":bool(ngo_sidebar and NgoAdministrator.objects.filter(ngo=application,user=user).exists()),
        "service_tasks":SERVICE_TASKS, "insight_tasks":INSIGHT_TASKS, "aid_enabled":True,
        "workspace_label":"Membership management" if target == "registration_reviews" else "Workspace",
    },status=400 if error and request.method == "POST" else 200))
