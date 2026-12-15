from django.urls import path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView
from services.organization_service.apps.ngos.api import sprint2 as v
urlpatterns=[path('api/schema/',SpectacularAPIView.as_view(),name='schema'),path('api/docs/',SpectacularSwaggerView.as_view(url_name='schema')),path('api/login/',v.login),path('api/logout/',v.logout),path('api/ngos/',v.onboard),path('api/ngos/<uuid:pk>/state/<str:action>/',v.ngo_state),path('api/ngos/<uuid:pk>/renew/',v.renew),path('api/profile/',v.profile),path('api/dashboard/',v.dashboard),path('api/beneficiaries/',v.beneficiaries),path('api/beneficiaries/me/',v.self_record),path('api/beneficiaries/<uuid:pk>/',v.beneficiary),path('api/beneficiaries/<uuid:pk>/application/',v.application),path('api/applications/<uuid:pk>/approve/',v.approve),path('api/beneficiaries/<uuid:pk>/digital-id/<str:action>/',v.digital),path('api/documents/<str:kind>/<uuid:pk>/upload/',v.upload),path('api/documents/<str:kind>/<uuid:pk>/download/',v.download),path('api/participants/<str:kind>/',v.participant),path('api/history/<str:kind>/',v.history)]
from django.views.generic import TemplateView

urlpatterns = [
    path(
        "api/docs/",
        TemplateView.as_view(
            template_name="api_dashboard.html"
        ),
        name="caregrid-api-dashboard",
    ),
    path(
        "api/swagger/",
        SpectacularSwaggerView.as_view(url_name="schema"),
        name="original-swagger",
    ),
] + urlpatterns
from services.organization_service.apps.ngos.api.database_overview import database_overview
urlpatterns += [path("api/database/overview/", database_overview, name="database-overview")]
