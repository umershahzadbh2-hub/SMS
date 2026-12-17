from django.contrib import admin

from .models import FeeType, Payment, Session, StudentFee


@admin.register(FeeType)
class FeeTypeAdmin(admin.ModelAdmin):
    list_display = ("name", "default_amount", "is_fine", "is_one_time", "is_active")


class PaymentInline(admin.TabularInline):
    model = Payment
    extra = 0
    readonly_fields = ("receipt_no",)


@admin.register(StudentFee)
class StudentFeeAdmin(admin.ModelAdmin):
    list_display = ("student", "fee_type", "session", "amount", "due_date")
    list_filter = ("session", "fee_type")
    search_fields = ("student__name", "student__admission_no")
    inlines = [PaymentInline]


@admin.register(Session)
class SessionAdmin(admin.ModelAdmin):
    list_display = ("year", "is_current")
