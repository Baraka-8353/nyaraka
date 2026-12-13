from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("akaunti/", include("accounts.urls")),
    path("", include("documents.urls")),
]

handler403 = "documents.views.permission_denied"
