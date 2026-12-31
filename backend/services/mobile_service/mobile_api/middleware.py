from django.utils.cache import add_never_cache_headers

class NoStoreMobileResponses:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        if request.path.startswith("/api/mobile/v1/"):
            add_never_cache_headers(response)
        return response


class SecuritySessionMiddleware:
    """Reject old sessions after an email/MFA change; preserve legacy version-zero sessions."""
    def __init__(self,get_response):
        self.get_response = get_response

    def __call__(self,request):
        from django.conf import settings
        from django.contrib.auth import logout
        from django.shortcuts import redirect
        from .models import AccountSecurity
        if settings.CAREGRID_INTEGRATED_ADMIN:
            if request.path_info.rstrip("/") == "/django-admin/login":
                return redirect("web_login")
            if request.user.is_authenticated:
                version = AccountSecurity.objects.filter(user=request.user).values_list("version",flat=True).first() or 0
                if version != request.session.get("cg_security_version",0):
                    logout(request)
                    return redirect("web_login")
                from .roles import mobile_only_role, mobile_security_allowed, MOBILE_ONLY_MESSAGE
                from django.contrib import messages
                from django.http import HttpResponseForbidden, JsonResponse
                mobile = mobile_only_role(request.user)
                scoped = request.session.get("cg_mobile_security_only")
                if mobile or scoped:
                    path = request.path_info
                    permitted = (
                        path in {"/account/security/", "/account/security/sign-in/", "/logout/"} or
                        (path == "/auth/google/start/" and request.method == "POST" and request.POST.get("mode") == "link") or
                        (path == "/auth/google/callback/" and request.session.get("cg_google_flow",{}).get("mode") == "link")
                    )
                    if not (scoped and mobile_security_allowed(request.user) and permitted):
                        # No web workspace or session-authenticated service API for mobile roles.
                        logout(request)
                        if path.startswith("/api/"):
                            return JsonResponse({"detail":MOBILE_ONLY_MESSAGE},status=403)
                        if path in {"/", "/login/", "/account/", "/workflows/", "/account/security/", "/account/security/sign-in/"}:
                            messages.error(request,MOBILE_ONLY_MESSAGE)
                            return redirect("mobile_security_login" if path.startswith("/account/security") else "web_login")
                        return HttpResponseForbidden(MOBILE_ONLY_MESSAGE)
        return self.get_response(request)
