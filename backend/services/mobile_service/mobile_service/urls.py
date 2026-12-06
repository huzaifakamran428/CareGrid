from django.contrib import admin
from django.urls import include, path

urlpatterns = [path("admin/", admin.site.urls), path("api/mobile/v1/", include("mobile_api.urls"))]
