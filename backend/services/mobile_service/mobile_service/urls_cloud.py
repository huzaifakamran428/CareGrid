from django.conf import settings
from django.contrib import admin
from django.urls import include, path


from django.shortcuts import render
from django.urls import reverse

def public_home(request):
    if request.user.is_authenticated:
        return portal.home(request)
    return render(request, "home.html", {
        "login_url": reverse("web_login"),
        "signup_url": reverse("web_login") + "?signup=1",
    })

urlpatterns = [path("api/mobile/v1/", include("mobile_api.urls"))]
if settings.CAREGRID_INTEGRATED_ADMIN:
    from mobile_api import portal, registration_portal
    from mobile_api.workflow_api import workspace
    from mobile_api.ngo_sections import register_partner
    urlpatterns += [
        path("", public_home, name="home"),
        path("workflows/", workspace, name="live_workflows"),
        path("django-admin/", admin.site.urls),
        path("login/", registration_portal.gateway, name="web_login"),
        path("account/", registration_portal.account, name="registration_account"),
        path("account/select-ngo/", registration_portal.select_ngo, name="registration_select_ngo"),
        path("ngo/partners/register/", register_partner, name="ngo_register_partner"),
        path("ngo/beneficiaries/register/", registration_portal.ngo_register_beneficiary, name="live_ngo_register_beneficiary"),
        path("ngo/beneficiaries/<int:pk>/action/", registration_portal.ngo_beneficiary_action, name="live_ngo_beneficiary_action"),
        path("ngo/beneficiaries/<int:pk>/photo/", registration_portal.ngo_beneficiary_photo, name="live_ngo_beneficiary_photo"),
        path("ngo/beneficiaries/<int:pk>/edit/", registration_portal.ngo_beneficiary_edit, name="live_ngo_beneficiary_edit"),
        path("membership/<uuid:pk>/administrator/", registration_portal.create_ngo_admin, name="live_create_ngo_admin"),
        path("membership/<uuid:pk>/administrator/manage/", registration_portal.manage_ngo_admin, name="live_manage_ngo_admin"),
        path("ngo/workspace/action/", registration_portal.ngo_workspace_action, name="live_ngo_workspace_action"),
        path("applications/", registration_portal.reviews, name="registration_reviews"),
        path("membership/register/", registration_portal.register_ngo, name="live_membership_register"),
        path("membership/<uuid:pk>/action/", registration_portal.membership_action, name="live_membership_action"),
        path("applications/<uuid:pk>/decision/", registration_portal.review, name="registration_review"),
        path("applications/documents/<int:pk>/", registration_portal.document, name="registration_document"),
        path("logout/", portal.sign_out, name="web_logout"),
        path("admin/", portal.home),
        path("admin-portal/", include(portal.admin_patterns)),
    ]

from django.http import HttpResponse

def health(request):
    return HttpResponse("ok", content_type="text/plain")

urlpatterns.insert(0, path("healthz/", health))

if settings.CAREGRID_INTEGRATED_ADMIN:
    from .cloud_previews import admin_preview

    urlpatterns.append(path("preview-files/<path:file_path>", admin_preview, name="preview_file"))

if settings.CAREGRID_INTEGRATED_ADMIN:
    from mobile_api import studio
    urlpatterns += [
        path("studio/", studio.page, {"required":"ngo-admin"}),
        path("campaign/", studio.page, {"required":"ngo"}),
        path("prescription-reader/", studio.page, {"required":"pharmacy"}),
        path("api/mobile/v1/campaign/", studio.Campaign.as_view()),
    ]
    from mobile_api import aid_portal
    from mobile_api.fundraising_workspace import fundraising_page
    urlpatterns += [
        path("ngo/aid/", aid_portal.submit, name="live_ngo_aid"),
        path("fundraising/", fundraising_page, name="fundraising_workspace"),
    ]
