from django.contrib import admin
from django.urls import path, include
from migration_app import views

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/", include("migration_app.urls")),
    path("", views.upload_files, name="home"),
]