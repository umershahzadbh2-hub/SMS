from django.urls import path

from . import views

urlpatterns = [
    path("", views.exam_list, name="exam_list"),
    path("add/", views.exam_create, name="exam_create"),
    path("<int:pk>/", views.exam_detail, name="exam_detail"),
    path("<int:pk>/edit/", views.exam_edit, name="exam_edit"),
    path("<int:pk>/delete/", views.exam_delete, name="exam_delete"),
    path("<int:pk>/marks/<int:subject_pk>/", views.marks_entry, name="marks_entry"),
    path("<int:pk>/card/<int:student_pk>/", views.result_card, name="result_card"),
    path("<int:pk>/cards/", views.exam_cards, name="exam_cards"),
    path("<int:pk>/sheet/", views.exam_sheet, name="exam_sheet"),
]
