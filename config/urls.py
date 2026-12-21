from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.contrib.auth.views import LogoutView
from django.urls import include, path, reverse_lazy
from django.views.static import serve


def favicon(request):
    return serve(request, "favicon.svg", document_root=settings.BASE_DIR / "static")

from visa_app.views import SecureLoginView

urlpatterns = [
    path(
        "favicon.ico",
        favicon,
        name="favicon",
    ),
    # Django's built-in admin panel
    path("admin/", admin.site.urls),
    # Custom Staff Login/Logout
    path("admin-panel/login/", SecureLoginView.as_view(), name="admin_login"),
    path(
        "admin-panel/logout/",
        LogoutView.as_view(next_page=reverse_lazy("admin_login")),
        name="admin_logout",
    ),
    # ⭐ REQUIRED FOR LANGUAGE SWITCHING (Bangla/English)
    path("i18n/", include("django.conf.urls.i18n")),
    # Send all other traffic to the Visa App (The "Visa Department")
    path("", include("visa_app.urls")),
]

# Serve media files (like uploaded documents) during development
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
