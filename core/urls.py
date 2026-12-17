from django.urls import path

from . import views

urlpatterns = [
    path("", views.dashboard, name="dashboard"),
    path("school-profile/", views.school_profile, name="school_profile"),
    path("backup/", views.backup_page, name="backup"),
    path("backup/create/", views.backup_create, name="backup_create"),
    path("backup/restore/", views.backup_restore, name="backup_restore"),
    path("backup/download/<str:name>/", views.backup_download, name="backup_download"),
    path("backup/delete/<str:name>/", views.backup_delete, name="backup_delete"),
    path("shutdown/", views.shutdown_app, name="shutdown_app"),
]
