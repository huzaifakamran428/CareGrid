from django.urls import path

from services.auth_service.apps.accounts.views.api_views import (
    LoginView,
    LogoutView,
    ProfileView,
    SystemAdminAccessView,
)

urlpatterns = [
    path("login/", LoginView.as_view(), name="login"),
    path("logout/", LogoutView.as_view(), name="logout"),
    path("profile/", ProfileView.as_view(), name="profile"),
    path(
        "access/system-admin/",
        SystemAdminAccessView.as_view(),
        name="system-admin-access",
    ),
]