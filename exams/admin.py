from django.contrib import admin

from .models import Exam, Result


@admin.register(Exam)
class ExamAdmin(admin.ModelAdmin):
    list_display = ("name", "school_class", "start_date", "end_date")
    list_filter = ("school_class",)


@admin.register(Result)
class ResultAdmin(admin.ModelAdmin):
    list_display = ("exam", "student", "subject", "obtained_marks")
    list_filter = ("exam",)
    search_fields = ("student__name", "student__admission_no")
