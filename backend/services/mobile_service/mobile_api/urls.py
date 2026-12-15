from django.urls import path
from .views import Login, Verify, Logout, Profile, AccountStatus, DigitalID
from .registration import Signup, SignupNgos
urlpatterns = [
    path("auth/signup/", Signup.as_view()),
    path("auth/signup/ngos/", SignupNgos.as_view()),
    path("auth/login/", Login.as_view()), path("auth/verify/", Verify.as_view()),
    path("auth/logout/", Logout.as_view()), path("beneficiary/me/", Profile.as_view()),
    path("beneficiary/me/status/", AccountStatus.as_view()), path("beneficiary/me/digital-id/", DigitalID.as_view()),
]

from .support import Complaints
urlpatterns += [path('beneficiary/me/complaints/', Complaints.as_view())]

from .workflow_api import WorkflowAPI
urlpatterns += [path("workflows/", WorkflowAPI.as_view()),path("workflows/<str:module>/", WorkflowAPI.as_view()),path("workflows/<str:module>/<int:pk>/download/", WorkflowAPI.as_view())]
