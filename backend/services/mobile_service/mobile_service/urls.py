from django.conf import settings
from django.contrib import admin
from django.urls import include, path

urlpatterns = [path("api/mobile/v1/", include("mobile_api.urls"))]
if settings.CAREGRID_INTEGRATED_ADMIN:
    from mobile_api import portal, registration_portal, aid_portal, subsidy_portal
    from mobile_api import security_portal, password_recovery, google_signin
    from mobile_api.workflow_api import workspace
    from mobile_api.ngo_sections import register_partner
    urlpatterns += [
        path("", portal.landing, name="home"),
        path("workflows/", workspace, name="live_workflows"),
        path("django-admin/", admin.site.urls),
        path("login/", registration_portal.gateway, name="web_login"),
        path("account/", registration_portal.account, name="registration_account"),
        path("account/security/", security_portal.preferences, name="security_preferences"),
        path("account/security/sign-in/", registration_portal.gateway, {"security_only":True}, name="mobile_security_login"),
        path("password/reset/", password_recovery.reset_request, name="security_reset_request"),
        path("password/reset/<uidb64>/<token>/", password_recovery.ResetConfirm.as_view(), name="security_reset_confirm"),
        path("password/reset/complete/", password_recovery.reset_complete, name="security_reset_complete"),
        path("auth/google/start/", google_signin.start, name="google_start"),
        path("auth/google/callback/", google_signin.callback, name="google_callback"),
        path("auth/google/mobile/<uuid:pk>/",google_signin.mobile_browser,name="google_mobile_browser"),
        path("account/select-ngo/", registration_portal.select_ngo, name="registration_select_ngo"),
        path("ngo/aid/", aid_portal.submit, name="live_ngo_aid"),
        path("ngo/subsidies/<int:pk>/assign/", subsidy_portal.assign_view, name="live_assign_subsidy"),
        path("ngo/subsidies/<int:pk>/oversight/", subsidy_portal.oversight_view, name="live_subsidy_oversight"),
        path("ngo/subsidies/budget/", subsidy_portal.budget_view, name="live_subsidy_budget"),
        path("ngo/partners/register/", register_partner, name="ngo_register_partner"),
        path("ngo/beneficiaries/register/", registration_portal.ngo_register_beneficiary, name="live_ngo_register_beneficiary"),
        path("ngo/beneficiaries/<int:pk>/action/", registration_portal.ngo_beneficiary_action, name="live_ngo_beneficiary_action"),
        path("ngo/beneficiaries/<int:pk>/photo/", registration_portal.ngo_beneficiary_photo, name="live_ngo_beneficiary_photo"),
        path("ngo/beneficiaries/<int:pk>/edit/", registration_portal.ngo_beneficiary_edit, name="live_ngo_beneficiary_edit"),
        path("membership/administrators/", registration_portal.ngo_administrators, name="ngo_administrators"),
        path("membership/administrators/<uuid:pk>/", registration_portal.ngo_administrator_detail, name="ngo_administrator_detail"),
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
    from modules.auth_module import preview_views
    urlpatterns += [
        path("features/", preview_views.library, name="preview_library"),
        path("features/<path:file_path>/", preview_views.show, name="preview_show"),
        path("preview-files/<path:file_path>", preview_views.file, name="preview_file"),
    ]
else:
    urlpatterns += [path("admin/", admin.site.urls)]

# CAR-310 live fundraising page.
if settings.CAREGRID_INTEGRATED_ADMIN:
    from mobile_api.fundraising_workspace import fundraising_page
    urlpatterns += [path("fundraising/", fundraising_page, name="fundraising_workspace")]

if settings.CAREGRID_PRIVATE_PILOT:
    from mobile_api.agentic_health import readiness
    urlpatterns += [path("_agentic_ready/", readiness)]

if settings.CAREGRID_INTEGRATED_ADMIN:
    from mobile_api import studio
    urlpatterns += [
        path("studio/", studio.page, {"required":"ngo-admin"}),
        path("campaign/", studio.page, {"required":"ngo"}),
        path("prescription-reader/", studio.page, {"required":"pharmacy"}),
        path("api/mobile/v1/campaign/", studio.Campaign.as_view()),
    ]
