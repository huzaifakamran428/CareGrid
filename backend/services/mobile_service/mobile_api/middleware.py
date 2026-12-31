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
        return self.get_response(request)
