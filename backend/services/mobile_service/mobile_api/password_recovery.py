"""Single-use Django reset tokens, fixed origin, no account enumeration or MFA bypass."""
import logging
from urllib.parse import urlsplit

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import SetPasswordForm
from django.contrib.auth.tokens import default_token_generator
from django.contrib.auth.views import PasswordResetConfirmView, INTERNAL_RESET_SESSION_TOKEN
from django.core.cache import cache
from django.core.mail import EmailMultiAlternatives
from django.db import transaction
from django.shortcuts import redirect, render
from django.template.loader import render_to_string
from django.urls import reverse, reverse_lazy
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods
from .account_security import email_address, digest, SecurityError, revoke_challenges, record_email

log = logging.getLogger(__name__)


def origin():
    parsed = urlsplit(settings.CAREGRID_PUBLIC_ORIGIN)
    if (parsed.scheme not in ("https", "http") or not parsed.hostname or parsed.username or
        parsed.password or parsed.path or parsed.query or parsed.fragment or
        (parsed.scheme != "https" and not (settings.DEBUG and parsed.hostname in ("localhost","127.0.0.1")))):
        raise SecurityError("Account recovery is not configured.",503)
    return settings.CAREGRID_PUBLIC_ORIGIN


def send_reset(email):
    email = email_address(email)
    key = "cg-reset:" + digest(email,"reset-limit")
    if not cache.add(key,True,60):
        # Same public response for repeat, missing and inactive accounts.
        return
    users = list(get_user_model().objects.filter(email__iexact=email,is_active=True,is_superuser=False)[:2])
    if len(users) != 1 or not users[0].has_usable_password():
        return
    user = users[0]
    url = origin() + reverse("security_reset_confirm", kwargs={
        "uidb64":urlsafe_base64_encode(force_bytes(user.pk)),
        "token":default_token_generator.make_token(user),
    })
    context = {"reset_url":url, "name":user.get_short_name() or "CareGrid member"}
    message = EmailMultiAlternatives(
        "CareGrid | Reset your password",render_to_string("security/reset_email.txt",context),
        to=[user.email])
    message.attach_alternative(render_to_string("security/reset_email.html",context),"text/html")
    try:
        if message.send(fail_silently=False) != 1:
            log.warning("CareGrid password reset delivery was not accepted.")
    except Exception:
        # Do not reveal which addresses exist or log tokens/recipient details.
        log.warning("CareGrid password reset email delivery failed.")


def private_page(response):
    # Same-origin form submissions must retain a referrer when Safari omits
    # Origin. Never disclose password/reset or account URLs cross-origin.
    response["Referrer-Policy"] = "same-origin"
    response["Content-Security-Policy"] = (
        "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; "
        "form-action 'self' https://accounts.google.com; frame-ancestors 'none'; base-uri 'none'")
    response["Cache-Control"] = "no-store, private"
    return response


def security_csrf_failure(request, reason=""):
    """Keep CSRF rejection strict; offer a fresh safe GET for stale form pages."""
    from django.views.csrf import csrf_failure
    path = request.path_info
    if not settings.CAREGRID_INTEGRATED_ADMIN or not (path == reverse("web_login") or path.startswith(("/account/security/", "/password/reset/", "/auth/google/"))):
        return csrf_failure(request, reason=reason)
    if path.startswith("/password/reset/"):
        retry_url, retry_label = reverse("security_reset_request"), "Request a new reset link"
    elif path == reverse("web_login"):
        retry_url, retry_label = reverse("web_login"), "Reload sign-in page"
    elif path == reverse("mobile_security_login"):
        retry_url, retry_label = reverse("mobile_security_login"), "Reload mobile security sign-in"
    elif getattr(request, "user", None) and request.user.is_authenticated:
        retry_url, retry_label = reverse("security_preferences"), "Reopen Security Preferences"
    else:
        retry_url, retry_label = reverse("web_login"), "Return to sign in"
    return private_page(render(request, "security/csrf_retry.html", {
        "retry_url": retry_url, "retry_label": retry_label,
    }, status=403))


@never_cache
@require_http_methods(["GET","POST"])
def reset_request(request):
    if request.method == "POST":
        key = "cg-reset-ip:" + digest(request.META.get("REMOTE_ADDR",""),"reset-limit")
        attempts = cache.get(key,0)
        if attempts >= 5:
            return private_page(render(request,"security/reset_request.html",{"error":"Try again later."},status=429))
        cache.set(key,attempts+1,3600)
        try:
            send_reset(request.POST.get("email",""))
        except SecurityError as exc:
            return private_page(render(request,"security/reset_request.html",{"error":str(exc)},status=exc.status))
        return private_page(render(request,"security/reset_request.html",{"submitted":True}))
    return private_page(render(request,"security/reset_request.html"))


class CareGridSetPasswordForm(SetPasswordForm):
    def clean(self):
        cleaned = super().clean()
        password = cleaned.get("new_password2")
        if password and len(password) > 128:
            from django.core.exceptions import ValidationError
            raise ValidationError("Use no more than 128 characters.")
        return cleaned


class ResetConfirm(PasswordResetConfirmView):
    template_name = "security/reset_confirm.html"
    form_class = CareGridSetPasswordForm
    success_url = reverse_lazy("security_reset_complete")
    post_reset_login = False

    def dispatch(self, *args, **kwargs):
        return private_page(super().dispatch(*args, **kwargs))

    def form_valid(self, form):
        with transaction.atomic():
            user = get_user_model().objects.select_for_update().get(pk=form.user.pk)
            if (not user.is_active or user.is_superuser or not user.has_usable_password() or
                    not default_token_generator.check_token(user,self.request.session.get(INTERNAL_RESET_SESSION_TOKEN,""))):
                self.validlink = False
                return self.render_to_response(self.get_context_data(form=form))
            form.user = user
            response = super().form_valid(form)
            revoke_challenges(user)
            # Do not change enrolled authenticator, Google link, or recovery codes.
            # An already configured TOTP with a mismatched email cannot be downgraded.
            from .account_security import profile, verified
            security = profile(user)
            if not (security and security.totp_ciphertext and not verified(user,security)):
                record_email(user)
            return response


@never_cache
def reset_complete(request):
    return private_page(render(request,"security/reset_complete.html"))
