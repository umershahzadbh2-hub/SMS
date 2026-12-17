from django.contrib import admin

from .models import SchoolClass, Subject


class SubjectInline(admin.TabularInline):
    model = Subject
    extra = 1


@admin.register(SchoolClass)
class SchoolClassAdmin(admin.ModelAdmin):
    list_display = ("name", "section", "is_active")
    list_filter = ("is_active",)
    search_fields = ("name",)
    inlines = [SubjectInline]
