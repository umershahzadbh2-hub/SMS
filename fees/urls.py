from django.urls import path

from . import views

urlpatterns = [
    path("", views.fee_list, name="fee_list"),
    path("assign/", views.fee_assign, name="fee_assign"),
    path("report/", views.fee_report, name="fee_report"),
    path("vouchers/", views.fee_vouchers, name="fee_vouchers"),
    path("defaulters/", views.fee_defaulters, name="fee_defaulters"),
    path("defaulters/excel/", views.fee_defaulters_excel, name="fee_defaulters_excel"),
    path("student/<int:student_id>/", views.student_fees, name="student_fees"),
    path("student/<int:student_id>/receive/", views.student_receive, name="student_receive"),
    path("sessions/", views.session_list, name="session_list"),
    path("sessions/<int:pk>/current/", views.session_set_current, name="session_set_current"),
    path("sessions/<int:pk>/delete/", views.session_delete, name="session_delete"),
    path("types/", views.fee_type_list, name="fee_type_list"),
    path("types/<int:pk>/edit/", views.fee_type_edit, name="fee_type_edit"),
    path("types/<int:pk>/delete/", views.fee_type_delete, name="fee_type_delete"),
    path("<int:pk>/", views.fee_detail, name="fee_detail"),
    path("<int:pk>/edit/", views.fee_edit, name="fee_edit"),
    path("<int:pk>/delete/", views.fee_delete, name="fee_delete"),
    path("receipt/<int:pk>/", views.receipt, name="receipt"),
    path("payments/<int:pk>/delete/", views.payment_delete, name="payment_delete"),
]
