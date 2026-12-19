from django.contrib import admin

from .models import Student


@admin.register(Student)
class StudentAdmin(admin.ModelAdmin):
    list_display = ("admission_no", "name", "father_name", "gender", "school_class", "status")
    list_filter = ("school_class", "gender", "status")
    search_fields = ("name", "father_name", "admission_no", "phone", "phone2", "phone3")
    readonly_fields = ("admission_no",)
