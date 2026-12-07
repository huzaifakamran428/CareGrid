from django.conf import settings
from django.contrib import admin
from django.urls import include, path

urlpatterns = [path("api/mobile/v1/", include("mobile_api.urls"))]
if settings.CAREGRID_INTEGRATED_ADMIN:
    from mobile_api import portal
    urlpatterns += [
        path("", portal.home, name="home"),
        path("login/", portal.sign_in, name="web_login"),
        path("logout/", portal.sign_out, name="web_logout"),
        path("admin/", portal.home),
        path("admin-portal/", include(portal.admin_patterns)),
    ]
    from modules.auth_module import preview_views
    urlpatterns += [
        path("features/", preview_views.library, name="preview_library"),
        path("features/<path:file_path>/", preview_views.show, name="preview_show"),
        path("preview-files/<path:file_path>", preview_views.file, name="preview_file"),
    ]
else:
    urlpatterns += [path("admin/", admin.site.urls)]
