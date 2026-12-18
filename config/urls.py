from django.conf import settings
from django.contrib import admin
from django.contrib.auth import views as auth_views
from django.contrib.auth.views import redirect_to_login
from django.contrib.messages.views import SuccessMessageMixin
from django.urls import include, path, re_path, reverse_lazy
from django.views.static import serve as media_serve

from core.forms import StyledPasswordChangeForm
from core.models import SchoolProfile


class PasswordChangePage(SuccessMessageMixin, auth_views.PasswordChangeView):
    """Any logged-in user can change their own password (stays logged in afterwards)."""

    form_class = StyledPasswordChangeForm
    template_name = "registration/password_change.html"
    success_url = reverse_lazy("dashboard")
    success_message = "Your password has been changed."


admin.site.site_header = f"{settings.SCHOOL_NAME} Administration"
admin.site.site_title = settings.SCHOOL_NAME

urlpatterns = [
    path("admin/", admin.site.urls),
    path(
        "accounts/login/",
        auth_views.LoginView.as_view(template_name="registration/login.html"),
        name="login",
    ),
    path("accounts/logout/", auth_views.LogoutView.as_view(), name="logout"),
    path("accounts/password/", PasswordChangePage.as_view(), name="password_change"),
    path("", include("core.urls")),
    path("classes/", include("academics.urls")),
    path("students/", include("students.urls")),
    path("fees/", include("fees.urls")),
    path("exams/", include("exams.urls")),
    # Users / Groups management (frontend). "manage/" does not clash with accounts/login/ etc.
    path("manage/", include("accounts.urls")),
]

# Serve uploaded files (school logo, student photos). Django's static() helper
# does nothing when DEBUG is off (as in the desktop exe), so serve them directly.
# In LAN mode other PCs can reach this URL, so a login is required. The only
# exception is the current school logo, which the login page itself shows.
def media_file(request, path):
    if not request.user.is_authenticated:
        profile = SchoolProfile.objects.first()
        if not (profile and profile.logo and path == profile.logo.name):
            return redirect_to_login(request.get_full_path())
    return media_serve(request, path, document_root=settings.MEDIA_ROOT)


urlpatterns += [
    re_path(r"^%s(?P<path>.*)$" % settings.MEDIA_URL.lstrip("/"), media_file),
]
