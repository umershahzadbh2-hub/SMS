from django.urls import path

from . import views

urlpatterns = [
    path("", views.class_list, name="class_list"),
    path("promote/", views.promote_students, name="promote_students"),
    path("add/", views.class_create, name="class_create"),
    path("<int:pk>/", views.class_detail, name="class_detail"),
    path("<int:pk>/edit/", views.class_edit, name="class_edit"),
    path("<int:pk>/delete/", views.class_delete, name="class_delete"),
    path("subjects/<int:pk>/delete/", views.subject_delete, name="subject_delete"),
]
