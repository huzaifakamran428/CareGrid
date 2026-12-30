"""Read-only, same-origin demo previews for verified System Admins."""
from copy import copy

from django.http import HttpResponseForbidden
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_safe

from mobile_api.portal import AdminWorkspaceMiddleware, is_system_admin
from modules.auth_module import preview_views


class CloudWorkspaceMiddleware(AdminWorkspaceMiddleware):
    def __call__(self, request):
        if request.path_info.startswith("/preview-files/") and is_system_admin(request.user):
            return self.get_response(request)
        return super().__call__(request)


@never_cache
@require_safe
def admin_preview(request, file_path):
    if not is_system_admin(request.user):
        return HttpResponseForbidden("System administrator access required.")
    # Adapt the existing allowlisted view without creating a persistent demo login.
    preview = copy(request)
    preview.session = {"cg_user": {"role": "admin"}}
    response = preview_views.file(preview, file_path=file_path)
    if response.status_code != 200:
        response["X-Frame-Options"] = "DENY"
    return response
