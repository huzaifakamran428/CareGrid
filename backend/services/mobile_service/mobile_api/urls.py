from django.urls import path
from .views import Login, Verify, Logout, Profile, AccountStatus, DigitalID
from .registration import Signup
urlpatterns = [
    path("auth/signup/", Signup.as_view()),
    path("auth/login/", Login.as_view()), path("auth/verify/", Verify.as_view()),
    path("auth/logout/", Logout.as_view()), path("beneficiary/me/", Profile.as_view()),
    path("beneficiary/me/status/", AccountStatus.as_view()), path("beneficiary/me/digital-id/", DigitalID.as_view()),
]
