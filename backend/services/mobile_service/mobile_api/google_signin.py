"""Google OpenID Connect: authorization code, PKCE, state, nonce and explicit linking."""
import base64
import hashlib
import secrets
from urllib.parse import urlencode

import requests
from google.auth.transport.requests import Request
from google.auth.exceptions import GoogleAuthError
from google.oauth2 import id_token
from django.conf import settings
from django.contrib import messages
from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.crypto import constant_time_compare
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_POST, require_http_methods
from .account_security import SecurityError, email_address, profile, verified, issue_challenge
from .password_recovery import origin, private_page
from .security_portal import google_configured, require_grant, change_complete, notify
from .models import AccountSecurity, MobileGoogleFlow

AUTH_ENDPOINT = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_ENDPOINT = "https://oauth2.googleapis.com/token"


class TimedGoogleRequest(Request):
    def __call__(self,url,method="GET",body=None,headers=None,timeout=10,**kwargs):
        return super().__call__(url,method,body,headers,timeout=min(timeout,10),**kwargs)


def callback_uri():
    return origin() + reverse("google_callback")


@never_cache
@require_POST
def start(request):
    if not google_configured():
        messages.error(request,"Google sign-in has not been configured by the CareGrid operator.")
        return redirect("web_login")
    mode = request.POST.get("mode","login")
    if mode not in ("login","link"):
        return redirect("web_login")
    if mode == "link":
        if not request.user.is_authenticated:
            return redirect("web_login")
        try:
            require_grant(request)
            if not verified(request.user):
                raise SecurityError("Verify the registered email before linking Google.")
        except SecurityError as exc:
            messages.error(request,str(exc))
            return redirect("security_preferences")
    elif request.user.is_authenticated:
        return redirect("web_login")
    return authorize(request,mode)

def authorize(request,mode,mobile_id=None):
    state, nonce, verifier = (secrets.token_urlsafe(32) for _ in range(3))
    request.session["cg_google_flow"] = {
        "state":state,"nonce":nonce,"verifier":verifier,"mode":mode,
        "user":request.user.pk if mode=="link" else None,
        "until":timezone.now().timestamp()+600,
        "mobile_id":str(mobile_id) if mobile_id else None,
    }
    challenge=base64.urlsafe_b64encode(hashlib.sha256(verifier.encode("ascii")).digest()).rstrip(b"=").decode("ascii")
    url=AUTH_ENDPOINT+"?"+urlencode({
        "client_id":settings.CAREGRID_GOOGLE_CLIENT_ID,"redirect_uri":callback_uri(),
        "response_type":"code","scope":"openid email","state":state,
        "nonce":nonce,"code_challenge":challenge,"code_challenge_method":"S256","prompt":"select_account",
    })
    response = redirect(url)
    response["Referrer-Policy"]="no-referrer"
    return response


def exchange(code,flow):
    response=requests.post(TOKEN_ENDPOINT,data={
        "client_id":settings.CAREGRID_GOOGLE_CLIENT_ID,"client_secret":settings.CAREGRID_GOOGLE_CLIENT_SECRET,
        "grant_type":"authorization_code","code":code,"redirect_uri":callback_uri(),
        "code_verifier":flow["verifier"],
    },timeout=10,allow_redirects=False)
    response.raise_for_status()
    claims=id_token.verify_oauth2_token(response.json()["id_token"],TimedGoogleRequest(),
                                         settings.CAREGRID_GOOGLE_CLIENT_ID)
    if (claims.get("email_verified") is not True or
            claims.get("iss") not in ("accounts.google.com","https://accounts.google.com") or
            not constant_time_compare(str(claims.get("nonce","")),flow["nonce"]) or
            not isinstance(claims.get("sub"),str) or not 0<len(claims["sub"])<=255 or
            (claims.get("azp") and claims["azp"]!=settings.CAREGRID_GOOGLE_CLIENT_ID)):
        raise SecurityError("Google did not confirm the required identity.")
    return claims["sub"], email_address(claims.get("email",""))


@never_cache
@require_GET
def callback(request):
    from .registration_portal import destination, complete_sign_in
    from .roles import mobile_only_role, mobile_security_allowed, mobile_role, MOBILE_ONLY_MESSAGE
    flow=request.session.get("cg_google_flow",{})
    mode=flow.get("mode")
    fallback="security_preferences" if mode=="link" and request.user.is_authenticated else "web_login"
    try:
        if (not google_configured() or not flow or mode not in ("login","link","mobile") or
            flow.get("until",0)<=timezone.now().timestamp() or
            not constant_time_compare(str(request.GET.get("state","")),flow.get("state",""))):
            raise SecurityError("Google sign-in expired or was cancelled. Start again.")
        # A stale callback must not consume a newer authorization attempt.
        # A matched callback, including a cancellation, consumes its state once.
        request.session.pop("cg_google_flow",None)
        if not 0<len(request.GET.get("code",""))<=4096:
            raise SecurityError("Google sign-in expired or was cancelled. Start again.")
        sub,email=exchange(request.GET["code"],flow)
        if mode=="link":
            if not request.user.is_authenticated or request.user.pk!=flow.get("user"):
                raise SecurityError("Sign in again before linking Google.")
            with transaction.atomic():
                user=get_user_model().objects.select_for_update().get(pk=request.user.pk)
                require_grant(request,user)
                security=AccountSecurity.objects.select_for_update().get(user=user)
                if not verified(user,security) or email!=user.email.lower() or not (mobile_security_allowed(user) if request.session.get("cg_mobile_security_only") else destination(user)):
                    raise SecurityError("The verified Google email must match your CareGrid email.")
                if security.google_sub and security.google_sub!=sub:
                    raise SecurityError("Disconnect the current Google account before linking another.")
                security.google_sub=sub
                change_complete(request,user,security)
            notify(email,"Google sign-in was linked to your CareGrid account.")
            messages.success(request,"Google sign-in linked. Use Google sign-in in the CareGrid mobile app." if request.session.get("cg_mobile_security_only") else "Google sign-in linked. On the website, you can sign in with Google without another CareGrid code. Password sign-in and security settings still require your selected verification method.")
            return redirect("security_preferences")
        if request.user.is_authenticated and mode=="login":
            raise SecurityError("Sign out before starting Google sign-in.")
        security=AccountSecurity.objects.select_related("user").filter(google_sub=sub).first()
        if not security or not security.user.is_active or not verified(security.user,security) or email!=security.user.email.lower():
            raise SecurityError("Google is not linked to an available CareGrid account. Sign in normally and link it in Security Preferences.")
        if mode == "login" and mobile_only_role(security.user):
            raise SecurityError(MOBILE_ONLY_MESSAGE,403)
        if mode == "mobile":
            if not mobile_role(security.user):
                raise SecurityError("This account cannot sign in to the mobile app.")
            # The browser never sees the polling secret or mobile bearer token.
            with transaction.atomic():
                handoff=MobileGoogleFlow.objects.select_for_update().filter(
                    pk=flow.get("mobile_id"),opened=True,consumed=False,
                    expires_at__gt=timezone.now(),challenge__isnull=True).first()
                if not handoff:
                    raise SecurityError("Mobile sign-in expired. Return to the app.")
                handoff.challenge=issue_challenge(security.user,google_sub=sub)
                handoff.save(update_fields=["challenge"])
            return private_page(render(request,"security/mobile_google.html",{"complete":True}))
        # Linked Google is an explicit alternative web sign-in method. Do not
        # issue a CareGrid OTP here. Recheck the link, verified email, account
        # and role under the same lock order as security preference changes.
        with transaction.atomic():
            user=get_user_model().objects.select_for_update().filter(pk=security.user_id).first()
            current=AccountSecurity.objects.select_for_update().filter(user=user,google_sub=sub).first() if user else None
            if user and mobile_only_role(user):
                raise SecurityError(MOBILE_ONLY_MESSAGE,403)
            if not user or not user.is_active or not current or not verified(user,current) or email!=user.email.lower() or not destination(user):
                raise SecurityError("Google is not linked to an available CareGrid account. Sign in normally and link it in Security Preferences.")
            # Google authenticates the session, not sensitive account changes.
            # Discard any old local login/step-up progress before rotating the
            # session and CSRF token with Django's normal sign-in function.
            from .security_portal import clear_grant
            clear_grant(request)
            response=complete_sign_in(request,user)
        # No HTML form is rendered at the callback, and the authorization code
        # in its URL is not sent as a referrer to the destination.
        response["Referrer-Policy"]="no-referrer"
        return response
    except SecurityError as exc:
        messages.error(request,str(exc))
    except (requests.RequestException, GoogleAuthError, ValueError, KeyError, IntegrityError):
        messages.error(request,"Google sign-in could not be verified. Try again.")
    if mode=="mobile":
        return private_page(render(request,"security/mobile_google.html",{"error":"Google sign-in did not complete. Return to the app and try again."},status=400))
    response=redirect(fallback)
    response["Referrer-Policy"]="no-referrer"
    return response


@never_cache
@require_http_methods(["GET","POST"])
def mobile_browser(request,pk):
    flow=MobileGoogleFlow.objects.filter(pk=pk,opened=False,consumed=False,expires_at__gt=timezone.now()).first()
    if not google_configured() or not flow:
        return private_page(render(request,"security/mobile_google.html",{"error":"This mobile sign-in link has expired."},status=400))
    if request.method=="POST":
        with transaction.atomic():
            flow=MobileGoogleFlow.objects.select_for_update().filter(pk=pk,opened=False,consumed=False,
                expires_at__gt=timezone.now()).first()
            if not flow:
                return private_page(render(request,"security/mobile_google.html",{"error":"This mobile sign-in link has expired."},status=400))
            flow.opened=True
            flow.save(update_fields=["opened"])
        return authorize(request,"mobile",mobile_id=pk)
    return private_page(render(request,"security/mobile_google.html"))
