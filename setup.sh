#!/usr/bin/env bash
# Complete setup — recreates the Visa Application Management System from zero.
# Run with:  bash setup.sh
set -euo pipefail

# ============================================================ 1. Clean
echo "=== 1. Cleaning previous attempts ==="
rm -rf .venv config visa_app templates static
rm -f manage.py db.sqlite3 .env requirements.txt .gitignore .env.example

# ============================================================ 2. venv
echo "=== 2. Creating venv with Python 3.12 ==="
python3.12 -m venv .venv
# shellcheck disable=SC1091
source .venv/bin/activate
python --version
pip install --upgrade pip
pip install "Django>=5.2,<6.0" python-dotenv

# ============================================================ 3. Django
echo "=== 3. Creating Django project ==="
django-admin startproject config .
python manage.py startapp visa_app
mkdir -p templates/visa_app static/css static/js
mkdir -p visa_app/management/commands
touch visa_app/management/__init__.py
touch visa_app/management/commands/__init__.py

# ============================================================ 4. Support files
echo "=== 4. Writing support files ==="
cat > requirements.txt <<'EOF'
Django>=5.2,<6.0
python-dotenv>=1.0
EOF

cat > .env.example <<'EOF'
DJANGO_SECRET_KEY=replace-me-with-a-long-random-string
DJANGO_DEBUG=True
DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1
MAX_UPLOAD_SIZE_MB=5
EOF
cp .env.example .env

cat > .gitignore <<'EOF'
__pycache__/
*.py[cod]
.venv/
db.sqlite3
media/
staticfiles/
.env
.DS_Store
EOF

# ============================================================ 5. config/settings.py
echo "=== 5. Writing config/ ==="
cat > config/settings.py <<'PYEOF'
"""Django settings — Visa Application Management System."""
from pathlib import Path
import os

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "dev-insecure-key-change-me")
DEBUG = os.environ.get("DJANGO_DEBUG", "True").lower() == "true"
ALLOWED_HOSTS = [
    h.strip()
    for h in os.environ.get("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1").split(",")
    if h.strip()
]

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "visa_app",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": BASE_DIR / "db.sqlite3",
    }
}

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]
LOGIN_URL = "/admin-panel/login/"
LOGIN_REDIRECT_URL = "/admin-panel/dashboard/"

LANGUAGE_CODE = "en-us"
TIME_ZONE = "Asia/Dhaka"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
STATIC_ROOT = BASE_DIR / "staticfiles"

MEDIA_URL = "media/"
MEDIA_ROOT = BASE_DIR / "media"

MAX_UPLOAD_SIZE = int(os.environ.get("MAX_UPLOAD_SIZE_MB", "5")) * 1024 * 1024
ALLOWED_UPLOAD_EXTENSIONS = [".pdf", ".jpg", ".jpeg", ".png"]
DATA_UPLOAD_MAX_MEMORY_SIZE = 20 * 1024 * 1024
FILE_UPLOAD_MAX_MEMORY_SIZE = 5 * 1024 * 1024

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

if not DEBUG:
    SECURE_SSL_REDIRECT = True
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_HSTS_SECONDS = 31_536_000
    SECURE_HSTS_INCLUDE_SUBDOMAINS = True
    SECURE_CONTENT_TYPE_NOSNIFF = True
    SECURE_REFERRER_POLICY = "same-origin"
PYEOF

cat > config/urls.py <<'PYEOF'
from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.contrib.auth.views import LoginView, LogoutView
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path(
        "admin-panel/login/",
        LoginView.as_view(template_name="visa_app/admin_login.html"),
        name="admin_login",
    ),
    path(
        "admin-panel/logout/",
        LogoutView.as_view(next_page="/admin-panel/login/"),
        name="admin_logout",
    ),
    path("", include("visa_app.urls")),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
PYEOF

# ============================================================ 6. visa_app/models.py
echo "=== 6. Writing visa_app/models.py ==="
cat > visa_app/models.py <<'PYEOF'
from __future__ import annotations

import random

from django.conf import settings
from django.db import models
from django.utils import timezone


class Country(models.Model):
    REGION_CHOICES = [
        ("Southeast Asia", "Southeast Asia"),
        ("East Asia", "East Asia"),
        ("Europe", "Europe"),
        ("Other Destinations", "Other Destinations"),
    ]
    name = models.CharField(max_length=120, unique=True)
    slug = models.SlugField(max_length=100, unique=True)
    iso_code = models.CharField(max_length=2, blank=True)
    region = models.CharField(max_length=40, choices=REGION_CHOICES, default="Other Destinations")
    is_active = models.BooleanField(default=True)
    sort_order = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["sort_order", "name"]

    def __str__(self):
        return self.name


class VisaCategory(models.Model):
    name = models.CharField(max_length=120, unique=True)
    slug = models.SlugField(max_length=100, unique=True)
    description = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class ApplicantProfile(models.Model):
    name = models.CharField(max_length=120, unique=True)
    slug = models.SlugField(max_length=120, unique=True)
    description = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class VisaType(models.Model):
    country = models.ForeignKey(Country, on_delete=models.CASCADE, related_name="visa_types")
    category = models.ForeignKey(VisaCategory, on_delete=models.CASCADE, related_name="visa_types")
    name = models.CharField(max_length=160)
    slug = models.SlugField(max_length=120)
    description = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["country__name", "category__name", "name"]
        unique_together = ("country", "slug")

    def __str__(self):
        return f"{self.country.name} · {self.name}"


class DocumentType(models.Model):
    DOCUMENT_GROUPS = [
        ("identity", "Identity Documents"),
        ("financial", "Financial Documents"),
        ("business", "Business Documents"),
        ("employment", "Employment Documents"),
        ("education", "Educational Documents"),
        ("travel", "Travel Documents"),
        ("additional", "Additional Documents"),
    ]
    name = models.CharField(max_length=200, unique=True)
    slug = models.SlugField(max_length=200, unique=True)
    description = models.TextField(blank=True)
    document_group = models.CharField(max_length=40, choices=DOCUMENT_GROUPS, default="additional")
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["document_group", "name"]

    def __str__(self):
        return self.name


class DocumentRequirement(models.Model):
    REQUIREMENT_TYPE_CHOICES = [
        ("mandatory", "Mandatory"),
        ("optional", "Optional"),
        ("conditional", "Conditional"),
        ("not_applicable", "Not Applicable"),
    ]
    VERIFICATION_STATUS_CHOICES = [
        ("draft", "Draft"),
        ("verified", "Verified"),
        ("needs_review", "Needs Review"),
        ("expired", "Expired / Outdated"),
        ("inactive", "Inactive"),
    ]
    country = models.ForeignKey(Country, on_delete=models.CASCADE, related_name="document_requirements")
    visa_type = models.ForeignKey(VisaType, null=True, blank=True, on_delete=models.CASCADE, related_name="document_requirements")
    category = models.ForeignKey(VisaCategory, null=True, blank=True, on_delete=models.SET_NULL, related_name="document_requirements")
    required_for_profiles = models.ManyToManyField(ApplicantProfile, related_name="required_documents", blank=True)
    document_type = models.ForeignKey(DocumentType, null=True, blank=True, on_delete=models.SET_NULL, related_name="requirements")
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    is_required = models.BooleanField(default=True)
    requirement_type = models.CharField(max_length=20, choices=REQUIREMENT_TYPE_CHOICES, default="mandatory")
    conditional_instructions = models.TextField(blank=True)
    allowed_extensions = models.CharField(max_length=200, blank=True, default=".pdf,.jpg,.jpeg,.png")
    max_file_size_kb = models.PositiveIntegerField(default=5120)
    sort_order = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)
    verification_status = models.CharField(max_length=30, choices=VERIFICATION_STATUS_CHOICES, default="draft")
    source_name = models.CharField(max_length=200, blank=True)
    official_source_url = models.URLField(blank=True)
    last_verified_date = models.DateField(null=True, blank=True)
    effective_date = models.DateField(null=True, blank=True)
    internal_notes = models.TextField(blank=True)
    verified_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True,
        on_delete=models.SET_NULL, related_name="verified_requirements",
    )

    class Meta:
        ordering = ["sort_order", "title"]

    def __str__(self):
        return self.title


class Application(models.Model):
    STATUS_CHOICES = [
        ("new", "New"),
        ("submitted", "Submitted"),
        ("under_review", "Under review"),
        ("needs_action", "Needs action"),
        ("approved", "Approved"),
        ("rejected", "Rejected"),
        ("archived", "Archived"),
    ]
    application_number = models.CharField(max_length=40, unique=True)
    profile = models.ForeignKey(ApplicantProfile, on_delete=models.PROTECT, related_name="applications")
    category = models.ForeignKey(VisaCategory, on_delete=models.PROTECT, related_name="applications")
    country = models.ForeignKey(Country, on_delete=models.PROTECT, related_name="applications")
    visa_type = models.ForeignKey(VisaType, on_delete=models.PROTECT, related_name="applications")

    full_name = models.CharField(max_length=150)
    email = models.EmailField(max_length=200)
    phone = models.CharField(max_length=30)
    passport_number = models.CharField(max_length=60)
    nationality = models.CharField(max_length=80, blank=True)
    date_of_birth = models.DateField(null=True, blank=True)
    address = models.TextField(blank=True)
    intended_travel_date = models.DateField(null=True, blank=True)

    whatsapp_number = models.CharField(max_length=30, blank=True)
    duration_of_stay_days = models.PositiveIntegerField(null=True, blank=True)
    purpose_of_travel = models.TextField(blank=True)

    sponsor_name = models.CharField(max_length=200, blank=True)
    sponsor_relationship = models.CharField(max_length=100, blank=True)
    sponsor_occupation = models.CharField(max_length=150, blank=True)
    sponsor_phone = models.CharField(max_length=30, blank=True)
    sponsor_address = models.TextField(blank=True)

    notes = models.TextField(blank=True)
    status = models.CharField(max_length=30, choices=STATUS_CHOICES, default="new")
    submitted_at = models.DateTimeField(default=timezone.now)
    checklist = models.JSONField(default=list, blank=True)
    last_updated = models.DateTimeField(auto_now=True)
    admin_notes = models.TextField(blank=True)
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
    )

    class Meta:
        ordering = ["-submitted_at", "-id"]

    def __str__(self):
        return self.application_number

    @classmethod
    def generate_number(cls):
        year = timezone.localtime().strftime("%Y")
        for _ in range(50):
            number = f"VISA-{year}-{random.randint(1, 99999):05d}"
            if not cls.objects.filter(application_number=number).exists():
                return number
        raise RuntimeError("Unable to generate application number.")

    def save(self, *args, **kwargs):
        if not self.application_number:
            self.application_number = self.generate_number()
        super().save(*args, **kwargs)

    def generate_document_checklist(self):
        qs = DocumentRequirement.objects.filter(country=self.country, is_active=True).filter(
            models.Q(visa_type=self.visa_type) | models.Q(visa_type__isnull=True)
        ).filter(
            models.Q(category=self.category) | models.Q(category__isnull=True)
        ).filter(
            models.Q(required_for_profiles__isnull=True) | models.Q(required_for_profiles=self.profile)
        ).distinct().order_by("sort_order", "title")
        return [
            {
                "id": r.pk, "title": r.title, "description": r.description,
                "is_required": r.requirement_type == "mandatory",
                "requirement_type": r.requirement_type,
            }
            for r in qs
        ]


class ApplicationDocumentRequirement(models.Model):
    STATUS_CHOICES = [
        ("pending", "Pending"),
        ("uploaded", "Uploaded"),
        ("verified", "Verified"),
        ("rejected", "Rejected"),
        ("not_applicable", "Not Applicable"),
    ]
    application = models.ForeignKey(Application, on_delete=models.CASCADE, related_name="document_requirements")
    source_requirement = models.ForeignKey(
        DocumentRequirement, null=True, blank=True,
        on_delete=models.SET_NULL, related_name="application_snapshots",
    )
    document_type = models.ForeignKey(
        DocumentType, null=True, blank=True,
        on_delete=models.SET_NULL, related_name="application_snapshots",
    )
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    is_required = models.BooleanField(default=True)
    is_conditional = models.BooleanField(default=False)
    conditional_instructions = models.TextField(blank=True)
    sort_order = models.PositiveIntegerField(default=0)
    status = models.CharField(max_length=30, choices=STATUS_CHOICES, default="pending")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["sort_order", "title"]

    def __str__(self):
        return f"{self.application.application_number} · {self.title}"


class ApplicationDocument(models.Model):
    VALIDATION_STATUS_CHOICES = [
        ("pending", "Pending"),
        ("valid", "Valid"),
        ("invalid", "Invalid"),
    ]
    application = models.ForeignKey(Application, on_delete=models.CASCADE, related_name="documents")
    requirement = models.ForeignKey(
        DocumentRequirement, null=True, blank=True,
        on_delete=models.SET_NULL, related_name="application_documents",
    )
    requirement_snapshot = models.ForeignKey(
        ApplicationDocumentRequirement, null=True, blank=True,
        on_delete=models.SET_NULL, related_name="documents",
    )
    document_name = models.CharField(max_length=200)
    file = models.FileField(upload_to="visa_documents/%Y/%m/%d/")
    original_filename = models.CharField(max_length=255, blank=True)
    validation_status = models.CharField(max_length=20, choices=VALIDATION_STATUS_CHOICES, default="pending")
    uploaded_at = models.DateTimeField(auto_now_add=True)
    is_verified = models.BooleanField(default=False)
    admin_note = models.TextField(blank=True)

    class Meta:
        ordering = ["uploaded_at", "document_name"]

    def __str__(self):
        return f"{self.application.application_number} · {self.document_name}"


class ApplicationNote(models.Model):
    application = models.ForeignKey(Application, on_delete=models.CASCADE, related_name="application_notes")
    author = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL)
    content = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]

    def __str__(self):
        return f"Note for {self.application.application_number}"


class ApplicationStatusHistory(models.Model):
    application = models.ForeignKey(Application, on_delete=models.CASCADE, related_name="status_history")
    previous_status = models.CharField(max_length=30, blank=True)
    new_status = models.CharField(max_length=30)
    changed_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL)
    changed_at = models.DateTimeField(auto_now_add=True)
    note = models.TextField(blank=True)

    class Meta:
        ordering = ["-changed_at"]

    def __str__(self):
        return f"{self.application.application_number} · {self.previous_status} → {self.new_status}"


class ChinaPersonalInformation(models.Model):
    application = models.OneToOneField(Application, on_delete=models.CASCADE, related_name="china_personal_info")
    employer_name = models.CharField(max_length=200, blank=True)
    employer_address = models.TextField(blank=True)
    employment_start_date = models.DateField(null=True, blank=True)
    employer_contact_number = models.CharField(max_length=30, blank=True)
    designation = models.CharField(max_length=150, blank=True)
    supervisor_name = models.CharField(max_length=150, blank=True)
    supervisor_phone = models.CharField(max_length=30, blank=True)
    city_to_stay = models.CharField(max_length=150, blank=True)
    arrival_date = models.DateField(null=True, blank=True)
    departure_date = models.DateField(null=True, blank=True)
    max_days_to_stay = models.PositiveIntegerField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"China info · {self.application.application_number}"


class EducationRecord(models.Model):
    LEVEL_CHOICES = [
        ("high_school", "High School"),
        ("college", "College"),
        ("last_education", "Last Education"),
    ]
    china_info = models.ForeignKey(ChinaPersonalInformation, on_delete=models.CASCADE, related_name="education_records")
    level = models.CharField(max_length=30, choices=LEVEL_CHOICES)
    years_from = models.PositiveIntegerField(null=True, blank=True)
    years_to = models.PositiveIntegerField(null=True, blank=True)
    institution_name = models.CharField(max_length=200, blank=True)
    major = models.CharField(max_length=200, blank=True)
    sort_order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["level", "sort_order"]

    def __str__(self):
        return f"{self.get_level_display()} · {self.institution_name or '—'}"


class FamilyMember(models.Model):
    RELATION_CHOICES = [
        ("father", "Father"),
        ("mother", "Mother"),
        ("spouse", "Spouse"),
        ("child_1", "Child 1"),
        ("child_2", "Child 2"),
    ]
    china_info = models.ForeignKey(ChinaPersonalInformation, on_delete=models.CASCADE, related_name="family_members")
    relation = models.CharField(max_length=20, choices=RELATION_CHOICES)
    name = models.CharField(max_length=200, blank=True)
    nationality = models.CharField(max_length=80, blank=True)
    date_of_birth = models.DateField(null=True, blank=True)
    is_applicable = models.BooleanField(default=True)

    class Meta:
        ordering = ["relation"]
        unique_together = ("china_info", "relation")

    def __str__(self):
        return f"{self.get_relation_display()} · {self.name or '—'}"
PYEOF

# ============================================================ 7. visa_app/admin.py
echo "=== 7. Writing visa_app/admin.py ==="
cat > visa_app/admin.py <<'PYEOF'
from django.contrib import admin

from .models import (
    ApplicantProfile, Application, ApplicationDocument,
    ApplicationDocumentRequirement, ApplicationNote, ApplicationStatusHistory,
    ChinaPersonalInformation, Country, DocumentRequirement, DocumentType,
    EducationRecord, FamilyMember, VisaCategory, VisaType,
)


@admin.register(Country)
class CountryAdmin(admin.ModelAdmin):
    list_display = ["name", "iso_code", "region", "is_active", "sort_order"]
    list_filter = ["region", "is_active"]
    search_fields = ["name", "iso_code"]


@admin.register(VisaCategory)
class VisaCategoryAdmin(admin.ModelAdmin):
    list_display = ["name", "is_active"]
    list_filter = ["is_active"]
    search_fields = ["name"]


@admin.register(ApplicantProfile)
class ApplicantProfileAdmin(admin.ModelAdmin):
    list_display = ["name", "slug", "is_active"]
    list_filter = ["is_active"]
    search_fields = ["name"]


@admin.register(VisaType)
class VisaTypeAdmin(admin.ModelAdmin):
    list_display = ["country", "category", "name", "is_active"]
    list_filter = ["country", "category", "is_active"]
    search_fields = ["name", "country__name"]


@admin.register(DocumentType)
class DocumentTypeAdmin(admin.ModelAdmin):
    list_display = ["name", "document_group", "is_active"]
    list_filter = ["document_group", "is_active"]
    search_fields = ["name", "slug"]


@admin.register(DocumentRequirement)
class DocumentRequirementAdmin(admin.ModelAdmin):
    list_display = [
        "title", "country", "visa_type", "category", "document_type",
        "requirement_type", "verification_status", "is_active",
    ]
    list_filter = ["country", "category", "requirement_type", "verification_status", "is_active"]
    search_fields = ["title", "country__name"]
    filter_horizontal = ["required_for_profiles"]
    autocomplete_fields = ["document_type"]


class ApplicationDocumentInline(admin.TabularInline):
    model = ApplicationDocument
    extra = 0
    fields = ["document_name", "file", "is_verified", "admin_note"]
    readonly_fields = ["uploaded_at"]


@admin.register(Application)
class ApplicationAdmin(admin.ModelAdmin):
    list_display = ["application_number", "full_name", "country", "visa_type", "status", "submitted_at"]
    list_filter = ["status", "country", "category", "profile"]
    search_fields = ["application_number", "full_name", "phone", "passport_number", "email"]
    readonly_fields = ["application_number", "submitted_at", "last_updated"]
    inlines = [ApplicationDocumentInline]


@admin.register(ApplicationDocument)
class ApplicationDocumentAdmin(admin.ModelAdmin):
    list_display = ["application", "document_name", "original_filename", "is_verified", "uploaded_at"]
    list_filter = ["is_verified"]
    search_fields = ["document_name", "application__application_number"]


@admin.register(ApplicationDocumentRequirement)
class SnapshotAdmin(admin.ModelAdmin):
    list_display = ["application", "title", "is_required", "is_conditional", "status"]
    list_filter = ["status", "is_required", "is_conditional"]


@admin.register(ApplicationNote)
class ApplicationNoteAdmin(admin.ModelAdmin):
    list_display = ["application", "author", "created_at"]


@admin.register(ApplicationStatusHistory)
class StatusHistoryAdmin(admin.ModelAdmin):
    list_display = ["application", "previous_status", "new_status", "changed_by", "changed_at"]
    readonly_fields = ["previous_status", "new_status", "changed_by", "changed_at"]


class EduInline(admin.TabularInline):
    model = EducationRecord
    extra = 0


class FamInline(admin.TabularInline):
    model = FamilyMember
    extra = 0


@admin.register(ChinaPersonalInformation)
class ChinaAdmin(admin.ModelAdmin):
    list_display = ["application", "employer_name", "city_to_stay", "arrival_date"]
    search_fields = ["application__application_number", "employer_name"]
    inlines = [EduInline, FamInline]


admin.site.register(EducationRecord)
admin.site.register(FamilyMember)
PYEOF

# ============================================================ 8. visa_app/forms.py
echo "=== 8. Writing visa_app/forms.py ==="
cat > visa_app/forms.py <<'PYEOF'
from django import forms

from .models import ApplicantProfile, Country, VisaCategory, VisaType


class VisaApplicationForm(forms.Form):
    profile = forms.ModelChoiceField(
        queryset=ApplicantProfile.objects.filter(is_active=True),
        empty_label=None, widget=forms.HiddenInput,
    )
    category = forms.ModelChoiceField(
        queryset=VisaCategory.objects.filter(is_active=True),
        empty_label="Select visa category",
    )
    country = forms.ModelChoiceField(
        queryset=Country.objects.filter(is_active=True),
        empty_label="Select destination country",
    )
    visa_type = forms.ModelChoiceField(
        queryset=VisaType.objects.filter(is_active=True),
        empty_label="Select visa type",
    )

    full_name = forms.CharField(max_length=150, widget=forms.TextInput(attrs={"placeholder": "Full name as on passport"}))
    email = forms.EmailField(max_length=200, widget=forms.EmailInput(attrs={"placeholder": "you@example.com"}))
    phone = forms.CharField(max_length=30, widget=forms.TextInput(attrs={"placeholder": "+8801XXXXXXXXX"}))
    whatsapp_number = forms.CharField(max_length=30, required=False, widget=forms.TextInput(attrs={"placeholder": "If different from phone"}))
    passport_number = forms.CharField(max_length=60, widget=forms.TextInput(attrs={"placeholder": "Passport number"}))
    nationality = forms.CharField(max_length=80, required=False, widget=forms.TextInput(attrs={"placeholder": "e.g. Bangladeshi"}))
    date_of_birth = forms.DateField(widget=forms.DateInput(attrs={"type": "date"}))
    address = forms.CharField(widget=forms.Textarea(attrs={"rows": 3, "placeholder": "Current address"}))
    intended_travel_date = forms.DateField(required=False, widget=forms.DateInput(attrs={"type": "date"}))
    duration_of_stay_days = forms.IntegerField(required=False, min_value=1, max_value=365, widget=forms.NumberInput(attrs={"placeholder": "e.g. 14"}))
    purpose_of_travel = forms.CharField(required=False, widget=forms.Textarea(attrs={"rows": 2, "placeholder": "e.g. Business meeting, tourism"}))
    notes = forms.CharField(required=False, widget=forms.Textarea(attrs={"rows": 2, "placeholder": "Anything else we should know?"}))

    sponsor_name = forms.CharField(max_length=200, required=False)
    sponsor_relationship = forms.CharField(max_length=100, required=False)
    sponsor_occupation = forms.CharField(max_length=150, required=False)
    sponsor_phone = forms.CharField(max_length=30, required=False)
    sponsor_address = forms.CharField(widget=forms.Textarea(attrs={"rows": 2}), required=False)

    def clean(self):
        cleaned = super().clean()
        country = cleaned.get("country")
        visa_type = cleaned.get("visa_type")
        if country and visa_type and visa_type.country_id != country.pk:
            self.add_error("visa_type", "This visa type does not match the selected country.")
        return cleaned


class ChinaPersonalInformationForm(forms.Form):
    employer_name = forms.CharField(max_length=200, required=False)
    employer_address = forms.CharField(widget=forms.Textarea(attrs={"rows": 2}), required=False)
    employment_start_date = forms.DateField(required=False, widget=forms.DateInput(attrs={"type": "date"}))
    employer_contact_number = forms.CharField(max_length=30, required=False)
    designation = forms.CharField(max_length=150, required=False)
    supervisor_name = forms.CharField(max_length=150, required=False)
    supervisor_phone = forms.CharField(max_length=30, required=False)

    city_to_stay = forms.CharField(max_length=150, required=False)
    arrival_date = forms.DateField(required=False, widget=forms.DateInput(attrs={"type": "date"}))
    departure_date = forms.DateField(required=False, widget=forms.DateInput(attrs={"type": "date"}))
    max_days_to_stay = forms.IntegerField(required=False, min_value=1)

    edu_high_years_from = forms.IntegerField(required=False)
    edu_high_years_to = forms.IntegerField(required=False)
    edu_high_institution = forms.CharField(max_length=200, required=False)
    edu_high_major = forms.CharField(max_length=200, required=False)

    edu_college_years_from = forms.IntegerField(required=False)
    edu_college_years_to = forms.IntegerField(required=False)
    edu_college_institution = forms.CharField(max_length=200, required=False)
    edu_college_major = forms.CharField(max_length=200, required=False)

    edu_last_years_from = forms.IntegerField(required=False)
    edu_last_years_to = forms.IntegerField(required=False)
    edu_last_institution = forms.CharField(max_length=200, required=False)
    edu_last_major = forms.CharField(max_length=200, required=False)

    father_name = forms.CharField(max_length=200, required=False)
    father_nationality = forms.CharField(max_length=80, required=False)
    father_dob = forms.DateField(required=False, widget=forms.DateInput(attrs={"type": "date"}))

    mother_name = forms.CharField(max_length=200, required=False)
    mother_nationality = forms.CharField(max_length=80, required=False)
    mother_dob = forms.DateField(required=False, widget=forms.DateInput(attrs={"type": "date"}))

    spouse_name = forms.CharField(max_length=200, required=False)
    spouse_nationality = forms.CharField(max_length=80, required=False)
    spouse_dob = forms.DateField(required=False, widget=forms.DateInput(attrs={"type": "date"}))

    child_1_name = forms.CharField(max_length=200, required=False)
    child_1_nationality = forms.CharField(max_length=80, required=False)
    child_1_dob = forms.DateField(required=False, widget=forms.DateInput(attrs={"type": "date"}))

    child_2_name = forms.CharField(max_length=200, required=False)
    child_2_nationality = forms.CharField(max_length=80, required=False)
    child_2_dob = forms.DateField(required=False, widget=forms.DateInput(attrs={"type": "date"}))

    def to_models(self, application):
        from .models import ChinaPersonalInformation, EducationRecord, FamilyMember

        info, _ = ChinaPersonalInformation.objects.update_or_create(
            application=application,
            defaults={
                "employer_name": self.cleaned_data.get("employer_name", ""),
                "employer_address": self.cleaned_data.get("employer_address", ""),
                "employment_start_date": self.cleaned_data.get("employment_start_date"),
                "employer_contact_number": self.cleaned_data.get("employer_contact_number", ""),
                "designation": self.cleaned_data.get("designation", ""),
                "supervisor_name": self.cleaned_data.get("supervisor_name", ""),
                "supervisor_phone": self.cleaned_data.get("supervisor_phone", ""),
                "city_to_stay": self.cleaned_data.get("city_to_stay", ""),
                "arrival_date": self.cleaned_data.get("arrival_date"),
                "departure_date": self.cleaned_data.get("departure_date"),
                "max_days_to_stay": self.cleaned_data.get("max_days_to_stay"),
            },
        )

        edu_map = {
            "high_school": ("edu_high_years_from", "edu_high_years_to", "edu_high_institution", "edu_high_major"),
            "college": ("edu_college_years_from", "edu_college_years_to", "edu_college_institution", "edu_college_major"),
            "last_education": ("edu_last_years_from", "edu_last_years_to", "edu_last_institution", "edu_last_major"),
        }
        for level, (yf, yt, inst, mj) in edu_map.items():
            if any(self.cleaned_data.get(k) for k in (yf, yt, inst, mj)):
                EducationRecord.objects.update_or_create(
                    china_info=info, level=level,
                    defaults={
                        "years_from": self.cleaned_data.get(yf) or None,
                        "years_to": self.cleaned_data.get(yt) or None,
                        "institution_name": self.cleaned_data.get(inst, ""),
                        "major": self.cleaned_data.get(mj, ""),
                    },
                )

        fam_map = {
            "father": ("father_name", "father_nationality", "father_dob"),
            "mother": ("mother_name", "mother_nationality", "mother_dob"),
            "spouse": ("spouse_name", "spouse_nationality", "spouse_dob"),
            "child_1": ("child_1_name", "child_1_nationality", "child_1_dob"),
            "child_2": ("child_2_name", "child_2_nationality", "child_2_dob"),
        }
        for relation, (name_f, nat_f, dob_f) in fam_map.items():
            if any(self.cleaned_data.get(k) for k in (name_f, nat_f, dob_f)):
                FamilyMember.objects.update_or_create(
                    china_info=info, relation=relation,
                    defaults={
                        "name": self.cleaned_data.get(name_f, ""),
                        "nationality": self.cleaned_data.get(nat_f, ""),
                        "date_of_birth": self.cleaned_data.get(dob_f),
                    },
                )
PYEOF

# ============================================================ 9. visa_app/security.py
cat > visa_app/security.py <<'PYEOF'
"""File validation — magic-byte checks + safe filenames."""
from __future__ import annotations

import secrets
import string

MAGIC_SIGNATURES = {
    ".pdf": [b"%PDF-"],
    ".jpg": [b"\xff\xd8\xff"],
    ".jpeg": [b"\xff\xd8\xff"],
    ".png": [b"\x89PNG\r\n\x1a\n"],
}


def detect_real_extension(head: bytes, allowed: list[str]) -> str | None:
    for ext in allowed:
        for sig in MAGIC_SIGNATURES.get(ext, []):
            if head.startswith(sig):
                return ext
    return None


def safe_filename(original: str, extension: str) -> str:
    alphabet = string.ascii_letters + string.digits
    stem = "".join(secrets.choice(alphabet) for _ in range(24))
    return f"{stem}{extension}"
PYEOF

# ============================================================ 10. visa_app/views.py
echo "=== 9. Writing visa_app/views.py ==="
cat > visa_app/views.py <<'PYEOF'
from __future__ import annotations

import mimetypes
import os

from django.contrib import messages
from django.contrib.auth.decorators import login_required, user_passes_test
from django.db.models import Q
from django.http import FileResponse, Http404, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_GET

from .forms import ChinaPersonalInformationForm, VisaApplicationForm
from .models import (
    ApplicantProfile, Application, ApplicationDocument,
    ApplicationDocumentRequirement, ApplicationNote, ApplicationStatusHistory,
    Country, DocumentRequirement, VisaCategory, VisaType,
)
from .security import detect_real_extension, safe_filename


def _get_requirements(country, category, visa_type, profile):
    return (
        DocumentRequirement.objects
        .filter(country=country, is_active=True)
        .filter(Q(visa_type=visa_type) | Q(visa_type__isnull=True))
        .filter(Q(category=category) | Q(category__isnull=True))
        .filter(Q(required_for_profiles__isnull=True) | Q(required_for_profiles=profile))
        .select_related("document_type")
        .distinct()
        .order_by("sort_order", "title")
    )


def _validate_upload(file, requirement):
    ext = os.path.splitext(file.name)[1].lower()
    allowed = [e.strip().lower() for e in
               (requirement.allowed_extensions or ".pdf,.jpg,.jpeg,.png").split(",")]
    if ext not in allowed:
        return None, f"{requirement.title}: file type {ext} not allowed."
    if file.size > (requirement.max_file_size_kb or 5120) * 1024:
        return None, f"{requirement.title}: file too large."
    head = file.read(16)
    file.seek(0)
    real_ext = detect_real_extension(head, allowed)
    if not real_ext:
        return None, f"{requirement.title}: content does not match its extension."
    return safe_filename(file.name, real_ext), None


def apply_home(request):
    form = VisaApplicationForm()
    china_form = ChinaPersonalInformationForm()

    if request.method == "POST":
        form = VisaApplicationForm(request.POST)
        china_form = ChinaPersonalInformationForm(request.POST)

        if form.is_valid() and china_form.is_valid():
            country = form.cleaned_data["country"]
            category = form.cleaned_data["category"]
            visa_type = form.cleaned_data["visa_type"]
            profile = form.cleaned_data["profile"]
            requirements = list(_get_requirements(country, category, visa_type, profile))

            errors = []
            uploaded_by_req = {}
            for req in requirements:
                is_structured = (req.document_type and
                                 req.document_type.slug == "personal-information-form")
                if is_structured:
                    continue

                file = request.FILES.get(f"file_{req.pk}")
                na = request.POST.get(f"na_{req.pk}") == "1"

                if req.requirement_type == "mandatory" and not file:
                    errors.append(f"{req.title} is required.")
                if req.requirement_type == "conditional" and not file and not na:
                    errors.append(f"{req.title} is conditional — upload or mark Not Applicable.")
                if file:
                    name, err = _validate_upload(file, req)
                    if err:
                        errors.append(err)
                    else:
                        file.name = name
                        uploaded_by_req[req.pk] = file

            if errors:
                for e in errors:
                    messages.error(request, e)
            else:
                application = Application.objects.create(
                    profile=profile, category=category,
                    country=country, visa_type=visa_type,
                    full_name=form.cleaned_data["full_name"],
                    email=form.cleaned_data["email"],
                    phone=form.cleaned_data["phone"],
                    whatsapp_number=form.cleaned_data["whatsapp_number"],
                    passport_number=form.cleaned_data["passport_number"],
                    nationality=form.cleaned_data["nationality"] or "",
                    date_of_birth=form.cleaned_data["date_of_birth"],
                    address=form.cleaned_data["address"],
                    intended_travel_date=form.cleaned_data["intended_travel_date"],
                    duration_of_stay_days=form.cleaned_data["duration_of_stay_days"],
                    purpose_of_travel=form.cleaned_data["purpose_of_travel"],
                    sponsor_name=form.cleaned_data["sponsor_name"],
                    sponsor_relationship=form.cleaned_data["sponsor_relationship"],
                    sponsor_occupation=form.cleaned_data["sponsor_occupation"],
                    sponsor_phone=form.cleaned_data["sponsor_phone"],
                    sponsor_address=form.cleaned_data["sponsor_address"],
                    notes=form.cleaned_data["notes"],
                    status="submitted",
                )

                for req in requirements:
                    is_structured = (req.document_type and
                                     req.document_type.slug == "personal-information-form")
                    if is_structured:
                        status = "uploaded"
                    elif req.pk in uploaded_by_req:
                        status = "uploaded"
                    elif request.POST.get(f"na_{req.pk}") == "1":
                        status = "not_applicable"
                    else:
                        status = "pending"

                    snap = ApplicationDocumentRequirement.objects.create(
                        application=application,
                        source_requirement=req,
                        document_type=req.document_type,
                        title=req.title,
                        description=req.description,
                        is_required=req.requirement_type == "mandatory",
                        is_conditional=req.requirement_type == "conditional",
                        conditional_instructions=req.conditional_instructions,
                        sort_order=req.sort_order,
                        status=status,
                    )
                    if req.pk in uploaded_by_req:
                        ApplicationDocument.objects.create(
                            application=application,
                            requirement=req,
                            requirement_snapshot=snap,
                            document_name=req.title,
                            original_filename=request.FILES.get(f"file_{req.pk}").name,
                            file=uploaded_by_req[req.pk],
                            validation_status="valid",
                        )

                if country.slug == "china":
                    china_form.to_models(application)

                application.checklist = application.generate_document_checklist()
                application.save(update_fields=["checklist"])

                ApplicationStatusHistory.objects.create(
                    application=application,
                    previous_status="", new_status="submitted",
                    note="Application submitted by client.",
                )

                messages.success(
                    request,
                    f"Submitted. Your reference is {application.application_number}.",
                )
                return redirect("visa_confirmation", application_id=application.pk)
        else:
            messages.error(request, "Please fix the highlighted errors.")

    return render(request, "visa_app/apply.html", {
        "form": form,
        "china_form": china_form,
        "countries": Country.objects.filter(is_active=True).order_by("sort_order", "name"),
        "categories": VisaCategory.objects.filter(is_active=True),
        "profiles": ApplicantProfile.objects.filter(is_active=True).order_by("name"),
    })


@require_GET
def visa_types_json(request):
    qs = VisaType.objects.filter(is_active=True).select_related("category")
    if request.GET.get("country"):
        qs = qs.filter(country_id=request.GET["country"])
    return JsonResponse({
        "items": [{"id": v.pk, "name": v.name, "category": v.category.name}
                  for v in qs.order_by("name")]
    })


@require_GET
def checklist_json(request):
    try:
        country = Country.objects.get(pk=request.GET.get("country"), is_active=True)
        category = VisaCategory.objects.get(pk=request.GET.get("category"), is_active=True)
        profile = ApplicantProfile.objects.get(pk=request.GET.get("profile"), is_active=True)
        visa_type = VisaType.objects.get(pk=request.GET.get("visa_type"), country=country, is_active=True)
    except Exception:
        return JsonResponse({"error": "Invalid selection."}, status=400)

    reqs = _get_requirements(country, category, visa_type, profile)
    return JsonResponse({
        "items": [
            {
                "id": r.pk,
                "title": r.title,
                "description": r.description,
                "requirement_type": r.requirement_type,
                "conditional_instructions": r.conditional_instructions,
                "allowed_extensions": r.allowed_extensions,
                "max_file_size_kb": r.max_file_size_kb,
                "document_type_slug": r.document_type.slug if r.document_type else "",
            }
            for r in reqs
        ]
    })


def confirmation(request, application_id):
    application = get_object_or_404(Application, pk=application_id)
    return render(request, "visa_app/confirmation.html", {"application": application})


staff_required = user_passes_test(lambda u: u.is_authenticated and u.is_staff)


@login_required
@staff_required
def agency_dashboard(request):
    qs = (
        Application.objects
        .select_related("profile", "country", "category", "visa_type")
        .order_by("-submitted_at")
    )
    q = request.GET.get("q", "").strip()
    status = request.GET.get("status", "").strip()
    country_id = request.GET.get("country", "").strip()
    profile_id = request.GET.get("profile", "").strip()
    if q:
        qs = qs.filter(
            Q(application_number__icontains=q)
            | Q(full_name__icontains=q)
            | Q(phone__icontains=q)
        )
    if status:
        qs = qs.filter(status=status)
    if country_id:
        qs = qs.filter(country_id=country_id)
    if profile_id:
        qs = qs.filter(profile_id=profile_id)

    base = Application.objects.all()
    metrics = {
        "total": base.count(),
        "submitted": base.filter(status="submitted").count(),
        "under_review": base.filter(status="under_review").count(),
        "needs_action": base.filter(status="needs_action").count(),
        "approved": base.filter(status="approved").count(),
        "rejected": base.filter(status="rejected").count(),
        "by_profile": {
            p.name: base.filter(profile=p).count()
            for p in ApplicantProfile.objects.filter(is_active=True)
        },
    }
    return render(request, "visa_app/dashboard.html", {
        "applications": qs[:200],
        "metrics": metrics,
        "countries": Country.objects.filter(is_active=True),
        "profiles": ApplicantProfile.objects.filter(is_active=True),
        "status_choices": Application.STATUS_CHOICES,
        "filters": {"q": q, "status": status, "country": country_id, "profile": profile_id},
    })


@login_required
@staff_required
def application_detail(request, application_id):
    application = get_object_or_404(
        Application.objects.select_related("profile", "country", "category", "visa_type"),
        pk=application_id,
    )
    snapshots = application.document_requirements.select_related(
        "document_type", "source_requirement",
    ).prefetch_related("documents")
    china_info = getattr(application, "china_personal_info", None)

    if request.method == "POST":
        action = request.POST.get("action")
        if action == "update_status":
            new_status = request.POST.get("status", "")
            if new_status in dict(Application.STATUS_CHOICES) and new_status != application.status:
                prev = application.status
                application.status = new_status
                application.reviewed_by = request.user
                application.save(update_fields=["status", "reviewed_by", "last_updated"])
                ApplicationStatusHistory.objects.create(
                    application=application,
                    previous_status=prev, new_status=new_status,
                    changed_by=request.user,
                    note=request.POST.get("status_note", ""),
                )
                messages.success(request, f"Status updated to {new_status}.")
            return redirect("visa_application_detail", application_id=application.pk)

        if action == "add_note":
            content = request.POST.get("note", "").strip()
            if content:
                ApplicationNote.objects.create(
                    application=application, author=request.user, content=content,
                )
                messages.success(request, "Note added.")
            return redirect("visa_application_detail", application_id=application.pk)

        if action == "verify_document":
            doc_id = request.POST.get("document_id")
            doc = get_object_or_404(ApplicationDocument, pk=doc_id, application=application)
            doc.is_verified = True
            doc.save(update_fields=["is_verified"])
            return redirect("visa_application_detail", application_id=application.pk)

    return render(request, "visa_app/application_detail.html", {
        "application": application,
        "snapshots": snapshots,
        "china_info": china_info,
        "status_choices": Application.STATUS_CHOICES,
        "history": application.status_history.select_related("changed_by"),
        "notes": application.application_notes.select_related("author"),
    })


@login_required
@staff_required
def secure_document_download(request, document_id):
    doc = get_object_or_404(ApplicationDocument, pk=document_id)
    if not doc.file:
        raise Http404("No file.")
    try:
        fh = doc.file.open("rb")
    except FileNotFoundError:
        raise Http404("File missing on disk.")
    mime, _ = mimetypes.guess_type(doc.file.name)
    return FileResponse(
        fh, as_attachment=True,
        filename=doc.original_filename or os.path.basename(doc.file.name),
        content_type=mime or "application/octet-stream",
    )
PYEOF

# ============================================================ 11. visa_app/urls.py
cat > visa_app/urls.py <<'PYEOF'
from django.urls import path

from . import views

urlpatterns = [
    path("", views.apply_home, name="visa_apply"),
    path("confirm/<int:application_id>/", views.confirmation, name="visa_confirmation"),
    path("visa-types/", views.visa_types_json, name="visa_types_json"),
    path("checklist/", views.checklist_json, name="checklist_json"),
    path("admin-panel/dashboard/", views.agency_dashboard, name="agency_dashboard"),
    path("admin-panel/application/<int:application_id>/", views.application_detail, name="visa_application_detail"),
    path("admin-panel/document/<int:document_id>/download/", views.secure_document_download, name="secure_document_download"),
]
PYEOF

# ============================================================ 12. visa_app/seed.py
echo "=== 10. Writing visa_app/seed.py ==="
cat > visa_app/seed.py <<'PYEOF'
"""Seed data — 3 profiles · 5 priority countries with real agency checklists."""
from __future__ import annotations

from django.db import transaction


ACTIVE_PROFILES = [
    ("salaried-employee", "Employee (Salaried)"),
    ("student", "Student"),
    ("business-owner", "Business Owner"),
]

DOCUMENT_TYPES = [
    ("original-passport", "Original Passport", "identity"),
    ("passport-biodata", "Passport Biodata Copy", "identity"),
    ("passport-photograph", "Photo (Matte Paper)", "identity"),
    ("national-id-copy", "NID Copy", "identity"),
    ("personal-bank-statement", "Bank Statement", "financial"),
    ("bank-solvency-certificate", "Bank Solvency Certificate", "financial"),
    ("tin-certificate", "TIN Certificate", "financial"),
    ("income-tax-return", "Income Tax Certificate", "financial"),
    ("trade-license", "Trade License", "business"),
    ("company-letterhead", "Company Pad", "business"),
    ("visiting-card", "Visiting Card", "business"),
    ("salary-certificate", "Salary Certificate", "employment"),
    ("noc-letter", "NOC Letter", "employment"),
    ("student-id-card", "Student ID Card", "education"),
    ("confirmed-air-ticket", "Confirmed Air Ticket", "travel"),
    ("hotel-reservation", "Hotel Reservation", "travel"),
    ("travel-insurance", "Travel Insurance", "travel"),
    ("personal-information-form", "Personal Information Form (China)", "additional"),
    ("invitation-letter", "Invitation Letter", "additional"),
]

PRIORITY_COUNTRIES = [
    ("malaysia", "Malaysia", "Southeast Asia"),
    ("singapore", "Singapore", "Southeast Asia"),
    ("thailand", "Thailand", "Southeast Asia"),
    ("indonesia", "Indonesia", "Southeast Asia"),
    ("china", "China", "East Asia"),
]

OTHER_COUNTRIES = [
    ("japan", "Japan", "East Asia"),
    ("south-korea", "South Korea", "East Asia"),
    ("united-kingdom", "United Kingdom", "Europe"),
    ("germany", "Germany", "Europe"),
    ("france", "France", "Europe"),
    ("italy", "Italy", "Europe"),
    ("spain", "Spain", "Europe"),
    ("netherlands", "Netherlands", "Europe"),
    ("poland", "Poland", "Europe"),
    ("sweden", "Sweden", "Europe"),
    ("finland", "Finland", "Europe"),
    ("denmark", "Denmark", "Europe"),
    ("ireland", "Ireland", "Europe"),
    ("australia", "Australia", "Other Destinations"),
    ("canada", "Canada", "Other Destinations"),
    ("united-states", "United States", "Other Destinations"),
]

SE_ASIA_SLUGS = {"malaysia", "singapore", "thailand", "indonesia"}


SE_ASIA_CHECKLIST = [
    (1, "passport-biodata", "Passport", {"business-owner": "mandatory", "salaried-employee": "mandatory", "student": "mandatory"}),
    (2, "passport-photograph", "Photo (Matte Paper)", {"business-owner": "mandatory", "salaried-employee": "mandatory", "student": "mandatory"}),
    (3, "trade-license", "Updated Trade License", {"business-owner": "mandatory"}),
    (4, "company-letterhead", "Company Pad", {"business-owner": "mandatory"}),
    (5, "visiting-card", "Visiting Card", {"business-owner": "optional"}),
    (6, "personal-bank-statement", "Bank Statement", {"business-owner": "mandatory", "salaried-employee": "mandatory", "student": "mandatory"}),
    (7, "bank-solvency-certificate", "Bank Solvency Certificate", {"business-owner": "mandatory", "salaried-employee": "conditional", "student": "conditional"}),
    (8, "student-id-card", "Student ID Card", {"student": "mandatory"}),
    (9, "noc-letter", "NOC Letter", {"salaried-employee": "conditional", "student": "conditional"}),
    (10, "salary-certificate", "Salary Certificate", {"salaried-employee": "mandatory"}),
    (11, "tin-certificate", "TIN Certificate", {"business-owner": "mandatory", "salaried-employee": "conditional"}),
    (12, "income-tax-return", "Income Tax Certificate", {"business-owner": "mandatory", "salaried-employee": "conditional"}),
    (13, "national-id-copy", "NID Copy", {"business-owner": "mandatory", "salaried-employee": "mandatory", "student": "mandatory"}),
    (14, "confirmed-air-ticket", "Confirmed Air Ticket", {"business-owner": "mandatory", "salaried-employee": "mandatory", "student": "mandatory"}),
    (15, "hotel-reservation", "Hotel Reservation", {"business-owner": "mandatory", "salaried-employee": "mandatory", "student": "mandatory"}),
    (16, "travel-insurance", "Travel Insurance", {"business-owner": "optional", "salaried-employee": "optional", "student": "optional"}),
]

CHINA_CHECKLIST = [
    (1, "original-passport", "Original Passport", {"business-owner": "mandatory", "salaried-employee": "mandatory", "student": "mandatory"}),
    (2, "passport-photograph", "Photo (Matte Paper)", {"business-owner": "mandatory", "salaried-employee": "mandatory", "student": "mandatory"}),
    (3, "trade-license", "Trade License", {"business-owner": "mandatory"}),
    (4, "company-letterhead", "Company Pad", {"business-owner": "mandatory"}),
    (5, "visiting-card", "Visiting Card", {"business-owner": "optional"}),
    (6, "personal-bank-statement", "Bank Statement", {"business-owner": "mandatory", "salaried-employee": "mandatory", "student": "mandatory"}),
    (7, "bank-solvency-certificate", "Bank Solvency Certificate", {"business-owner": "mandatory", "salaried-employee": "conditional", "student": "conditional"}),
    (8, "tin-certificate", "TIN Certificate", {"business-owner": "mandatory", "salaried-employee": "conditional"}),
    (9, "income-tax-return", "Income Tax Certificate", {"business-owner": "mandatory", "salaried-employee": "conditional"}),
    (10, "national-id-copy", "NID Copy", {"business-owner": "mandatory", "salaried-employee": "mandatory", "student": "mandatory"}),
    (11, "student-id-card", "Student ID Card", {"student": "mandatory"}),
    (12, "salary-certificate", "Salary Certificate", {"salaried-employee": "mandatory"}),
    (13, "personal-information-form", "Personal Information Form (Structured)", {"business-owner": "mandatory", "salaried-employee": "mandatory", "student": "mandatory"}),
    (14, "noc-letter", "NOC Letter", {"salaried-employee": "conditional", "student": "conditional"}),
    (15, "confirmed-air-ticket", "Confirmed Air Ticket", {"business-owner": "mandatory", "salaried-employee": "mandatory", "student": "mandatory"}),
    (16, "hotel-reservation", "Hotel Reservation", {"business-owner": "mandatory", "salaried-employee": "mandatory", "student": "mandatory"}),
    (17, "travel-insurance", "Travel Insurance", {"business-owner": "optional", "salaried-employee": "optional", "student": "optional"}),
    (18, "invitation-letter", "Invitation Letter (Business)", {"business-owner": "conditional"}),
]

CONDITIONAL_NOTES = {
    "bank-solvency-certificate": "Required if the embassy requests proof of solvency.",
    "noc-letter": "Required if you need leave approval from your employer or institution.",
    "tin-certificate": "Required if you are a taxpayer.",
    "income-tax-return": "Required if you have filed income tax.",
    "invitation-letter": "Required for Business category applicants travelling for a business meeting.",
}


def seed_demo_data():
    from .models import ApplicantProfile, Country, VisaCategory, VisaType

    for slug, name in ACTIVE_PROFILES:
        ApplicantProfile.objects.update_or_create(slug=slug, defaults={"name": name, "is_active": True})

    for slug, name in [
        ("tourist-visitor", "Tourist / Visitor"),
        ("business", "Business"),
        ("student-study", "Student / Study"),
        ("employment-work", "Employment / Work"),
    ]:
        VisaCategory.objects.update_or_create(slug=slug, defaults={"name": name, "is_active": True})

    for slug, name, region in PRIORITY_COUNTRIES + OTHER_COUNTRIES:
        Country.objects.update_or_create(
            slug=slug, defaults={"name": name, "region": region, "is_active": True},
        )

    for country in Country.objects.all():
        for cat in VisaCategory.objects.all():
            VisaType.objects.update_or_create(
                country=country, slug=f"{country.slug}-{cat.slug}",
                defaults={"category": cat, "name": f"{country.name} {cat.name} Visa", "is_active": True},
            )


def seed_phase3_data(reset=False):
    from .models import (
        ApplicantProfile, Country, DocumentRequirement, DocumentType,
        VisaCategory, VisaType,
    )

    with transaction.atomic():
        deleted = 0
        if reset:
            deleted, _ = DocumentRequirement.objects.all().delete()

        profile_objs = {}
        for slug, name in ACTIVE_PROFILES:
            obj, _ = ApplicantProfile.objects.update_or_create(
                slug=slug, defaults={"name": name, "is_active": True},
            )
            profile_objs[slug] = obj

        type_objs = {}
        for slug, name, group in DOCUMENT_TYPES:
            obj, _ = DocumentType.objects.update_or_create(
                slug=slug, defaults={"name": name, "document_group": group, "is_active": True},
            )
            type_objs[slug] = obj

        country_map = {c.slug: c for c in Country.objects.all()}
        category_map = {c.slug: c for c in VisaCategory.objects.all()}
        visa_type_map = {(vt.country.slug, vt.category.slug): vt
                        for vt in VisaType.objects.select_related("country", "category")}

        created = 0

        def _seed(country_slug, category_slug, checklist):
            nonlocal created
            country = country_map.get(country_slug)
            category = category_map.get(category_slug)
            visa_type = visa_type_map.get((country_slug, category_slug))
            if not (country and category and visa_type):
                return
            for sort_order, doc_slug, title, profile_status in checklist:
                dtype = type_objs.get(doc_slug)
                if not dtype:
                    continue
                groups = {}
                for p_slug, req_type in profile_status.items():
                    groups.setdefault(req_type, []).append(p_slug)
                for req_type, p_slugs in groups.items():
                    req, _ = DocumentRequirement.objects.update_or_create(
                        country=country, visa_type=visa_type, category=category,
                        title=title, requirement_type=req_type,
                        defaults={
                            "document_type": dtype,
                            "description": f"{title} required for this application.",
                            "is_required": req_type == "mandatory",
                            "conditional_instructions":
                                CONDITIONAL_NOTES.get(doc_slug, "")
                                if req_type == "conditional" else "",
                            "allowed_extensions": ".pdf,.jpg,.jpeg,.png",
                            "max_file_size_kb": 5120,
                            "sort_order": sort_order,
                            "is_active": True,
                            "verification_status": "verified",
                            "source_name": "Agency-supplied checklist",
                        },
                    )
                    req.required_for_profiles.set([profile_objs[s] for s in p_slugs])
                    created += 1

        for slug in SE_ASIA_SLUGS:
            _seed(slug, "tourist-visitor", SE_ASIA_CHECKLIST)
        _seed("china", "tourist-visitor", CHINA_CHECKLIST)
        _seed("china", "business", CHINA_CHECKLIST)

        return {
            "reset_deleted": deleted,
            "profiles": ApplicantProfile.objects.filter(is_active=True).count(),
            "document_types": DocumentType.objects.count(),
            "requirements": DocumentRequirement.objects.count(),
        }
PYEOF

# ============================================================ 13. management command
cat > visa_app/management/commands/seed_demo.py <<'PYEOF'
from django.core.management.base import BaseCommand

from visa_app.seed import seed_demo_data, seed_phase3_data


class Command(BaseCommand):
    help = "Seed base data and real agency checklists."

    def add_arguments(self, parser):
        parser.add_argument("--reset", action="store_true",
                            help="Delete all requirements first.")

    def handle(self, *args, **options):
        seed_demo_data()
        summary = seed_phase3_data(reset=options["reset"])
        if summary["reset_deleted"]:
            self.stdout.write(self.style.WARNING(
                f"Reset: deleted {summary['reset_deleted']} requirement rows."
            ))
        self.stdout.write(self.style.SUCCESS(
            f"Seeded: {summary['profiles']} profiles, "
            f"{summary['document_types']} document types, "
            f"{summary['requirements']} requirements."
        ))
PYEOF

# ============================================================ 14. Templates
echo "=== 11. Writing templates ==="
cat > templates/base.html <<'HTMLEOF'
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{% block title %}Visa Application{% endblock %}</title>
    <script src="https://cdn.tailwindcss.com"></script>
    <link rel="stylesheet" href="{% load static %}{% static 'css/site.css' %}">
</head>
<body class="bg-gray-50 text-gray-900 min-h-screen flex flex-col">
<header class="bg-blue-900 text-white shadow">
    <div class="max-w-6xl mx-auto px-4 py-4 flex items-center justify-between">
        <a href="/" class="text-lg font-semibold">Visa Consultancy</a>
        <nav class="flex gap-4 text-sm">
            <a href="/" class="hover:text-blue-200">Apply</a>
            <a href="/admin-panel/dashboard/" class="hover:text-blue-200">Staff</a>
        </nav>
    </div>
</header>
<main class="flex-1 max-w-6xl w-full mx-auto px-4 py-6">
    {% if messages %}
        <div class="mb-4 space-y-2">
            {% for message in messages %}
                <div class="px-4 py-3 rounded border
                    {% if message.tags == 'success' %}bg-green-50 border-green-200 text-green-800
                    {% elif message.tags == 'error' %}bg-red-50 border-red-200 text-red-800
                    {% else %}bg-blue-50 border-blue-200 text-blue-800{% endif %}">
                    {{ message }}
                </div>
            {% endfor %}
        </div>
    {% endif %}
    {% block content %}{% endblock %}
</main>
<footer class="border-t border-gray-200 bg-white">
    <div class="max-w-6xl mx-auto px-4 py-4 text-sm text-gray-500">
        &copy; {% now "Y" %} Visa Consultancy.
    </div>
</footer>
{% block extra_scripts %}{% endblock %}
</body>
</html>
HTMLEOF

cat > templates/visa_app/apply.html <<'HTMLEOF'
{% extends "base.html" %}
{% load static %}
{% block title %}Apply for a Visa{% endblock %}

{% block content %}
<div class="max-w-4xl mx-auto">
    <h1 class="text-2xl font-semibold text-blue-900 mb-1">Visa Application</h1>
    <p class="text-gray-600 mb-4 text-sm">No account required. About 5 minutes.</p>

    <div class="flex items-center gap-2 mb-6 text-xs flex-wrap">
        <div class="step-dot px-3 py-1 rounded bg-gray-200" data-dot="1">1 Profile</div>
        <div class="step-dot px-3 py-1 rounded bg-gray-200" data-dot="2">2 Destination</div>
        <div class="step-dot px-3 py-1 rounded bg-gray-200" data-dot="3">3 Details</div>
        <div class="step-dot px-3 py-1 rounded bg-gray-200" data-dot="4">4 Documents</div>
        <div class="step-dot px-3 py-1 rounded bg-gray-200" data-dot="5">5 China Form</div>
        <div class="step-dot px-3 py-1 rounded bg-gray-200" data-dot="6">6 Review</div>
    </div>

    <form method="post" enctype="multipart/form-data" id="applyForm"
          class="bg-white shadow rounded-lg p-6 space-y-6">
        {% csrf_token %}
        {{ form.profile }}

        {% if form.errors %}
            <div class="bg-red-50 border border-red-200 text-red-800 rounded px-3 py-2 text-sm">
                <ul class="list-disc list-inside">
                    {% for field, errs in form.errors.items %}
                        {% for e in errs %}<li><strong>{{ field }}</strong>: {{ e }}</li>{% endfor %}
                    {% endfor %}
                </ul>
            </div>
        {% endif %}

        <section data-step="1">
            <h2 class="text-lg font-semibold mb-4">Who is applying?</h2>
            <div class="grid grid-cols-1 md:grid-cols-3 gap-3">
                {% for p in profiles %}
                    <button type="button"
                            class="profile-card border-2 rounded-lg p-5 text-left hover:border-blue-500"
                            data-profile-id="{{ p.pk }}">
                        <div class="text-3xl mb-2">
                            {% if p.slug == "salaried-employee" %}\xf0\x9f\x92\xbc
                            {% elif p.slug == "student" %}\xf0\x9f\x8e\x93
                            {% else %}\xf0\x9f\x8f\xa2{% endif %}
                        </div>
                        <div class="font-semibold">{{ p.name }}</div>
                    </button>
                {% endfor %}
            </div>
        </section>

        <section data-step="2" class="hidden">
            <h2 class="text-lg font-semibold mb-4">Where are you going?</h2>
            <div class="grid md:grid-cols-3 gap-4">
                <div><label class="block text-sm mb-1">Country</label>{{ form.country }}</div>
                <div><label class="block text-sm mb-1">Category</label>{{ form.category }}</div>
                <div><label class="block text-sm mb-1">Visa type</label>
                    <select name="visa_type" id="id_visa_type" class="w-full border rounded px-3 py-2">
                        <option value="">Select visa type</option>
                    </select>
                </div>
            </div>
        </section>

        <section data-step="3" class="hidden">
            <h2 class="text-lg font-semibold mb-4">Your details</h2>
            <div class="grid md:grid-cols-2 gap-4">
                {% for field in form %}
                    {% if field.name in "full_name,email,phone,whatsapp_number,passport_number,nationality,date_of_birth,address,intended_travel_date,duration_of_stay_days,purpose_of_travel,notes" %}
                        <div class="{% if field.name == 'address' or field.name == 'purpose_of_travel' or field.name == 'notes' %}md:col-span-2{% endif %}">
                            <label class="block text-sm mb-1">{{ field.label }}</label>{{ field }}
                            {% if field.errors %}<p class="text-xs text-red-600 mt-1">{{ field.errors.0 }}</p>{% endif %}
                        </div>
                    {% endif %}
                {% endfor %}
            </div>
        </section>

        <section data-step="4" class="hidden">
            <h2 class="text-lg font-semibold mb-1">Document checklist</h2>
            <p class="text-sm text-gray-500 mb-4">Required for your exact combination.</p>
            <div id="checklistContainer" class="space-y-3">
                <p class="text-gray-400 text-sm">Complete step 2 first.</p>
            </div>
        </section>

        <section data-step="5" class="hidden" id="chinaSection">
            <h2 class="text-lg font-semibold mb-4">China Personal Information</h2>
            <details class="border rounded mb-3" open>
                <summary class="px-4 py-2 bg-gray-50 font-medium cursor-pointer">Work</summary>
                <div class="p-4 grid md:grid-cols-2 gap-4">
                    {% for f in china_form %}
                        {% if f.name in "employer_name,employer_address,employment_start_date,employer_contact_number,designation,supervisor_name,supervisor_phone" %}
                            <div class="{% if f.name == 'employer_address' %}md:col-span-2{% endif %}">
                                <label class="block text-sm mb-1">{{ f.label }}</label>{{ f }}
                            </div>
                        {% endif %}
                    {% endfor %}
                </div>
            </details>
            <details class="border rounded mb-3">
                <summary class="px-4 py-2 bg-gray-50 font-medium cursor-pointer">Travel</summary>
                <div class="p-4 grid md:grid-cols-2 gap-4">
                    {% for f in china_form %}
                        {% if f.name in "city_to_stay,arrival_date,departure_date,max_days_to_stay" %}
                            <div><label class="block text-sm mb-1">{{ f.label }}</label>{{ f }}</div>
                        {% endif %}
                    {% endfor %}
                </div>
            </details>
            <details class="border rounded mb-3">
                <summary class="px-4 py-2 bg-gray-50 font-medium cursor-pointer">Education</summary>
                <div class="p-4 space-y-4">
                    <div class="grid md:grid-cols-4 gap-3">
                        <div><label class="block text-xs">High — From</label>{{ china_form.edu_high_years_from }}</div>
                        <div><label class="block text-xs">To</label>{{ china_form.edu_high_years_to }}</div>
                        <div><label class="block text-xs">Institution</label>{{ china_form.edu_high_institution }}</div>
                        <div><label class="block text-xs">Major</label>{{ china_form.edu_high_major }}</div>
                    </div>
                    <div class="grid md:grid-cols-4 gap-3">
                        <div><label class="block text-xs">College — From</label>{{ china_form.edu_college_years_from }}</div>
                        <div><label class="block text-xs">To</label>{{ china_form.edu_college_years_to }}</div>
                        <div><label class="block text-xs">Institution</label>{{ china_form.edu_college_institution }}</div>
                        <div><label class="block text-xs">Major</label>{{ china_form.edu_college_major }}</div>
                    </div>
                    <div class="grid md:grid-cols-4 gap-3">
                        <div><label class="block text-xs">Last — From</label>{{ china_form.edu_last_years_from }}</div>
                        <div><label class="block text-xs">To</label>{{ china_form.edu_last_years_to }}</div>
                        <div><label class="block text-xs">Institution</label>{{ china_form.edu_last_institution }}</div>
                        <div><label class="block text-xs">Major</label>{{ china_form.edu_last_major }}</div>
                    </div>
                </div>
            </details>
            <details class="border rounded">
                <summary class="px-4 py-2 bg-gray-50 font-medium cursor-pointer">Family</summary>
                <div class="p-4 space-y-3">
                    <div class="grid md:grid-cols-3 gap-3">
                        <div class="font-medium self-end">Father</div>
                        <div><label class="block text-xs">Name</label>{{ china_form.father_name }}</div>
                        <div><label class="block text-xs">Nationality</label>{{ china_form.father_nationality }}</div>
                        <div><label class="block text-xs">DOB</label>{{ china_form.father_dob }}</div>
                    </div>
                    <div class="grid md:grid-cols-3 gap-3">
                        <div class="font-medium self-end">Mother</div>
                        <div><label class="block text-xs">Name</label>{{ china_form.mother_name }}</div>
                        <div><label class="block text-xs">Nationality</label>{{ china_form.mother_nationality }}</div>
                        <div><label class="block text-xs">DOB</label>{{ china_form.mother_dob }}</div>
                    </div>
                    <div class="grid md:grid-cols-3 gap-3">
                        <div class="font-medium self-end">Spouse</div>
                        <div><label class="block text-xs">Name</label>{{ china_form.spouse_name }}</div>
                        <div><label class="block text-xs">Nationality</label>{{ china_form.spouse_nationality }}</div>
                        <div><label class="block text-xs">DOB</label>{{ china_form.spouse_dob }}</div>
                    </div>
                    <div class="grid md:grid-cols-3 gap-3">
                        <div class="font-medium self-end">Child 1</div>
                        <div><label class="block text-xs">Name</label>{{ china_form.child_1_name }}</div>
                        <div><label class="block text-xs">Nationality</label>{{ china_form.child_1_nationality }}</div>
                        <div><label class="block text-xs">DOB</label>{{ china_form.child_1_dob }}</div>
                    </div>
                    <div class="grid md:grid-cols-3 gap-3">
                        <div class="font-medium self-end">Child 2</div>
                        <div><label class="block text-xs">Name</label>{{ china_form.child_2_name }}</div>
                        <div><label class="block text-xs">Nationality</label>{{ china_form.child_2_nationality }}</div>
                        <div><label class="block text-xs">DOB</label>{{ china_form.child_2_dob }}</div>
                    </div>
                </div>
            </details>
        </section>

        <section data-step="6" class="hidden">
            <h2 class="text-lg font-semibold mb-4">Review</h2>
            <div id="reviewPanel" class="bg-gray-50 rounded p-4 text-sm space-y-2"></div>
        </section>

        <div class="flex justify-between pt-4 border-t">
            <button type="button" id="prevBtn" class="px-4 py-2 rounded border text-gray-700 hidden">← Back</button>
            <button type="button" id="nextBtn" class="ml-auto px-5 py-2 rounded bg-blue-900 text-white">Continue →</button>
            <button type="submit" id="submitBtn" class="ml-auto px-5 py-2 rounded bg-green-700 text-white hidden">Submit</button>
        </div>
    </form>
</div>
{% endblock %}

{% block extra_scripts %}
<script src="{% static 'js/apply.js' %}"></script>
{% endblock %}
HTMLEOF

cat > templates/visa_app/confirmation.html <<'HTMLEOF'
{% extends "base.html" %}
{% block title %}Submitted{% endblock %}
{% block content %}
<div class="max-w-2xl mx-auto bg-white shadow rounded-lg p-6">
    <h1 class="text-2xl font-semibold text-green-700 mb-2">Application submitted</h1>
    <p class="text-gray-700 mb-4">Thank you, {{ application.full_name }}.</p>
    <dl class="grid gap-3 text-sm">
        <div class="flex justify-between border-b py-2">
            <dt class="text-gray-500">Reference</dt>
            <dd class="font-mono font-semibold">{{ application.application_number }}</dd>
        </div>
        <div class="flex justify-between border-b py-2">
            <dt class="text-gray-500">Country</dt><dd>{{ application.country.name }}</dd>
        </div>
        <div class="flex justify-between border-b py-2">
            <dt class="text-gray-500">Category</dt><dd>{{ application.category.name }}</dd>
        </div>
        <div class="flex justify-between border-b py-2">
            <dt class="text-gray-500">Visa type</dt><dd>{{ application.visa_type.name }}</dd>
        </div>
        <div class="flex justify-between border-b py-2">
            <dt class="text-gray-500">Status</dt><dd>{{ application.get_status_display }}</dd>
        </div>
    </dl>
</div>
{% endblock %}
HTMLEOF

cat > templates/visa_app/admin_login.html <<'HTMLEOF'
{% extends "base.html" %}
{% block title %}Staff Login{% endblock %}
{% block content %}
<div class="max-w-md mx-auto mt-16 bg-white shadow rounded-lg p-8">
    <h1 class="text-xl font-semibold text-blue-900 mb-6">Staff Login</h1>
    {% if form.errors %}
        <p class="text-red-600 text-sm mb-3">Invalid credentials.</p>
    {% endif %}
    <form method="post" class="space-y-4">
        {% csrf_token %}
        <div><label class="block text-sm mb-1">Username</label>
            <input type="text" name="username" required autofocus class="w-full border rounded px-3 py-2"></div>
        <div><label class="block text-sm mb-1">Password</label>
            <input type="password" name="password" required class="w-full border rounded px-3 py-2"></div>
        <input type="hidden" name="next" value="/admin-panel/dashboard/">
        <button class="w-full bg-blue-900 text-white py-2 rounded">Sign in</button>
    </form>
</div>
{% endblock %}
HTMLEOF

cat > templates/visa_app/dashboard.html <<'HTMLEOF'
{% extends "base.html" %}
{% block title %}Admin Panel{% endblock %}
{% block content %}
<div class="flex items-center justify-between mb-6">
    <div>
        <h1 class="text-2xl font-semibold text-blue-900">Admin Panel</h1>
        <p class="text-gray-500 text-sm">Signed in as {{ user.username }}</p>
    </div>
</div>

<div class="grid grid-cols-2 md:grid-cols-6 gap-3 mb-6">
    <div class="bg-white rounded shadow p-4"><div class="text-xs text-gray-500">Total</div>
        <div class="text-2xl font-semibold">{{ metrics.total }}</div></div>
    <div class="bg-white rounded shadow p-4"><div class="text-xs text-gray-500">Submitted</div>
        <div class="text-2xl font-semibold text-blue-700">{{ metrics.submitted }}</div></div>
    <div class="bg-white rounded shadow p-4"><div class="text-xs text-gray-500">Under review</div>
        <div class="text-2xl font-semibold text-amber-600">{{ metrics.under_review }}</div></div>
    <div class="bg-white rounded shadow p-4"><div class="text-xs text-gray-500">Needs action</div>
        <div class="text-2xl font-semibold text-red-600">{{ metrics.needs_action }}</div></div>
    <div class="bg-white rounded shadow p-4"><div class="text-xs text-gray-500">Approved</div>
        <div class="text-2xl font-semibold text-green-700">{{ metrics.approved }}</div></div>
    <div class="bg-white rounded shadow p-4"><div class="text-xs text-gray-500">Rejected</div>
        <div class="text-2xl font-semibold text-red-700">{{ metrics.rejected }}</div></div>
</div>

<div class="grid grid-cols-3 gap-3 mb-6">
    {% for name, count in metrics.by_profile.items %}
        <div class="bg-white rounded shadow p-3">
            <div class="text-xs text-gray-500">{{ name }}</div>
            <div class="text-xl font-semibold">{{ count }}</div>
        </div>
    {% endfor %}
</div>

<form method="get" class="bg-white rounded shadow p-4 mb-4 flex flex-wrap gap-3 items-end">
    <div class="flex-1 min-w-[200px]">
        <label class="block text-xs text-gray-500 mb-1">Search</label>
        <input type="text" name="q" value="{{ filters.q }}" placeholder="Number / name / phone"
               class="w-full border rounded px-3 py-2">
    </div>
    <div><label class="block text-xs text-gray-500 mb-1">Status</label>
        <select name="status" class="border rounded px-3 py-2">
            <option value="">All</option>
            {% for v, l in status_choices %}<option value="{{ v }}" {% if filters.status == v %}selected{% endif %}>{{ l }}</option>{% endfor %}
        </select></div>
    <div><label class="block text-xs text-gray-500 mb-1">Country</label>
        <select name="country" class="border rounded px-3 py-2">
            <option value="">All</option>
            {% for c in countries %}<option value="{{ c.pk }}" {% if filters.country == c.pk|stringformat:"s" %}selected{% endif %}>{{ c.name }}</option>{% endfor %}
        </select></div>
    <div><label class="block text-xs text-gray-500 mb-1">Profile</label>
        <select name="profile" class="border rounded px-3 py-2">
            <option value="">All</option>
            {% for p in profiles %}<option value="{{ p.pk }}" {% if filters.profile == p.pk|stringformat:"s" %}selected{% endif %}>{{ p.name }}</option>{% endfor %}
        </select></div>
    <button class="bg-blue-900 text-white px-4 py-2 rounded">Filter</button>
    <a href="/admin-panel/dashboard/" class="text-sm text-gray-500 hover:underline">Reset</a>
</form>

<div class="bg-white rounded shadow overflow-x-auto">
    <table class="min-w-full text-sm">
        <thead class="bg-gray-100 text-left text-gray-600">
            <tr>
                <th class="px-4 py-2">Number</th><th class="px-4 py-2">Applicant</th>
                <th class="px-4 py-2">Profile</th><th class="px-4 py-2">Country</th>
                <th class="px-4 py-2">Category</th><th class="px-4 py-2">Submitted</th>
                <th class="px-4 py-2">Status</th><th class="px-4 py-2"></th>
            </tr>
        </thead>
        <tbody>
            {% for app in applications %}
                <tr class="border-t hover:bg-gray-50">
                    <td class="px-4 py-2 font-mono text-xs">{{ app.application_number }}</td>
                    <td class="px-4 py-2">{{ app.full_name }}<br><span class="text-xs text-gray-500">{{ app.phone }}</span></td>
                    <td class="px-4 py-2">{{ app.profile.name }}</td>
                    <td class="px-4 py-2">{{ app.country.name }}</td>
                    <td class="px-4 py-2">{{ app.category.name }}</td>
                    <td class="px-4 py-2 text-xs">{{ app.submitted_at|date:"Y-m-d H:i" }}</td>
                    <td class="px-4 py-2">
                        <span class="px-2 py-1 rounded text-xs
                            {% if app.status == 'approved' %}bg-green-100 text-green-800
                            {% elif app.status == 'rejected' %}bg-red-100 text-red-800
                            {% elif app.status == 'needs_action' %}bg-amber-100 text-amber-800
                            {% elif app.status == 'under_review' %}bg-blue-100 text-blue-800
                            {% else %}bg-gray-100 text-gray-800{% endif %}">
                            {{ app.get_status_display }}
                        </span>
                    </td>
                    <td class="px-4 py-2">
                        <a href="/admin-panel/application/{{ app.pk }}/" class="text-blue-700 hover:underline">Open</a>
                    </td>
                </tr>
            {% empty %}
                <tr><td colspan="8" class="text-center text-gray-500 py-8">No applications.</td></tr>
            {% endfor %}
        </tbody>
    </table>
</div>
{% endblock %}
HTMLEOF

cat > templates/visa_app/application_detail.html <<'HTMLEOF'
{% extends "base.html" %}
{% block title %}{{ application.application_number }}{% endblock %}
{% block content %}
<div class="mb-4">
    <a href="/admin-panel/dashboard/" class="text-sm text-gray-500 hover:underline">← Back</a>
    <h1 class="text-2xl font-semibold text-blue-900 font-mono">{{ application.application_number }}</h1>
    <p class="text-gray-600 text-sm">{{ application.full_name }} · {{ application.country.name }} · {{ application.visa_type.name }}</p>
</div>

<div class="grid md:grid-cols-3 gap-4">
    <div class="md:col-span-2 space-y-4">
        <div class="bg-white rounded shadow p-5">
            <h2 class="font-semibold mb-3">Applicant</h2>
            <dl class="grid grid-cols-2 gap-3 text-sm">
                <div><dt class="text-gray-500">Email</dt><dd>{{ application.email }}</dd></div>
                <div><dt class="text-gray-500">Phone</dt><dd>{{ application.phone }}</dd></div>
                <div><dt class="text-gray-500">Passport</dt><dd>{{ application.passport_number }}</dd></div>
                <div><dt class="text-gray-500">DOB</dt><dd>{{ application.date_of_birth|date:"Y-m-d" }}</dd></div>
                <div class="col-span-2"><dt class="text-gray-500">Address</dt><dd>{{ application.address }}</dd></div>
            </dl>
        </div>

        <div class="bg-white rounded shadow p-5">
            <h2 class="font-semibold mb-3">Checklist</h2>
            <table class="min-w-full text-sm">
                <thead class="bg-gray-50 text-left">
                    <tr>
                        <th class="px-3 py-2">Document</th><th class="px-3 py-2">Type</th>
                        <th class="px-3 py-2">Status</th><th class="px-3 py-2">File</th>
                    </tr>
                </thead>
                <tbody>
                    {% for snap in snapshots %}
                        <tr class="border-t">
                            <td class="px-3 py-2">{{ snap.title }}</td>
                            <td class="px-3 py-2 text-xs">
                                {% if snap.is_conditional %}<span class="text-amber-700">Conditional</span>
                                {% elif snap.is_required %}<span class="text-red-700">Required</span>
                                {% else %}<span class="text-gray-600">Optional</span>{% endif %}
                            </td>
                            <td class="px-3 py-2">
                                {% if snap.status == "uploaded" %}<span class="text-blue-700">Uploaded</span>
                                {% elif snap.status == "not_applicable" %}<span class="text-gray-500">N/A</span>
                                {% else %}<span class="text-gray-400">Pending</span>{% endif %}
                            </td>
                            <td class="px-3 py-2 text-xs">
                                {% for doc in snap.documents.all %}
                                    <div class="flex items-center gap-2">
                                        <a href="/admin-panel/document/{{ doc.pk }}/download/" class="text-blue-700 hover:underline">Download</a>
                                        {% if doc.is_verified %}<span class="text-green-700">✓</span>
                                        {% else %}
                                            <form method="post" class="inline">
                                                {% csrf_token %}
                                                <input type="hidden" name="action" value="verify_document">
                                                <input type="hidden" name="document_id" value="{{ doc.pk }}">
                                                <button class="text-xs text-amber-700 hover:underline">Verify</button>
                                            </form>
                                        {% endif %}
                                    </div>
                                {% endfor %}
                            </td>
                        </tr>
                    {% endfor %}
                </tbody>
            </table>
        </div>

        {% if china_info %}
            <div class="bg-white rounded shadow p-5">
                <h2 class="font-semibold mb-3">China Personal Information</h2>
                <dl class="grid grid-cols-2 gap-3 text-sm">
                    <div><dt class="text-gray-500">Employer</dt><dd>{{ china_info.employer_name|default:"—" }}</dd></div>
                    <div><dt class="text-gray-500">Designation</dt><dd>{{ china_info.designation|default:"—" }}</dd></div>
                    <div><dt class="text-gray-500">City</dt><dd>{{ china_info.city_to_stay|default:"—" }}</dd></div>
                    <div><dt class="text-gray-500">Arrival</dt><dd>{{ china_info.arrival_date|date:"Y-m-d"|default:"—" }}</dd></div>
                    <div><dt class="text-gray-500">Departure</dt><dd>{{ china_info.departure_date|date:"Y-m-d"|default:"—" }}</dd></div>
                </dl>
            </div>
        {% endif %}

        <div class="bg-white rounded shadow p-5">
            <h2 class="font-semibold mb-3">Status history</h2>
            <ul class="space-y-2 text-sm">
                {% for h in history %}
                    <li class="border-l-2 border-blue-300 pl-3">
                        <div>{{ h.previous_status|default:"∅" }} → <strong>{{ h.new_status }}</strong></div>
                        <div class="text-xs text-gray-500">{{ h.changed_at|date:"Y-m-d H:i" }}
                            {% if h.changed_by %} · {{ h.changed_by.username }}{% endif %}</div>
                    </li>
                {% empty %}
                    <li class="text-gray-400">No history.</li>
                {% endfor %}
            </ul>
        </div>
    </div>

    <div class="space-y-4">
        <div class="bg-white rounded shadow p-5">
            <h2 class="font-semibold mb-3">Update status</h2>
            <form method="post" class="space-y-3">
                {% csrf_token %}
                <input type="hidden" name="action" value="update_status">
                <select name="status" class="w-full border rounded px-3 py-2">
                    {% for v, l in status_choices %}
                        <option value="{{ v }}" {% if application.status == v %}selected{% endif %}>{{ l }}</option>
                    {% endfor %}
                </select>
                <textarea name="status_note" rows="2" placeholder="Note" class="w-full border rounded px-3 py-2 text-sm"></textarea>
                <button class="w-full bg-blue-900 text-white py-2 rounded">Update</button>
            </form>
        </div>
        <div class="bg-white rounded shadow p-5">
            <h2 class="font-semibold mb-3">Add note</h2>
            <form method="post" class="space-y-2">
                {% csrf_token %}
                <input type="hidden" name="action" value="add_note">
                <textarea name="note" rows="3" required class="w-full border rounded px-3 py-2 text-sm"></textarea>
                <button class="w-full bg-gray-700 text-white py-2 rounded">Add</button>
            </form>
        </div>
        <div class="bg-white rounded shadow p-5">
            <h2 class="font-semibold mb-3">Internal notes</h2>
            <ul class="space-y-2 text-sm">
                {% for n in notes %}
                    <li class="border-l-2 border-gray-300 pl-3">
                        <div class="text-xs text-gray-500">{{ n.created_at|date:"Y-m-d H:i" }}</div>
                        <div>{{ n.content }}</div>
                    </li>
                {% empty %}<li class="text-gray-400">No notes.</li>{% endfor %}
            </ul>
        </div>
    </div>
</div>
{% endblock %}
HTMLEOF

# ============================================================ 15. Static
echo "=== 12. Writing static files ==="
cat > static/css/site.css <<'CSSEOF'
form input[type="text"],
form input[type="email"],
form input[type="date"],
form input[type="number"],
form input[type="file"],
form select,
form textarea {
    width: 100%;
    border: 1px solid #d1d5db;
    border-radius: 0.375rem;
    padding: 0.5rem 0.75rem;
    background: #fff;
}
form input:focus,
form select:focus,
form textarea:focus {
    outline: none;
    box-shadow: 0 0 0 2px #93c5fd;
    border-color: #3b82f6;
}
CSSEOF

cat > static/js/apply.js <<'JSEOF'
(function () {
    const form = document.getElementById("applyForm");
    if (!form) return;

    const steps = form.querySelectorAll("section[data-step]");
    const dots = document.querySelectorAll(".step-dot");
    const nextBtn = document.getElementById("nextBtn");
    const prevBtn = document.getElementById("prevBtn");
    const submitBtn = document.getElementById("submitBtn");
    const profileInput = form.querySelector('input[name="profile"]');
    const countrySel = form.querySelector('select[name="country"]');
    const categorySel = form.querySelector('select[name="category"]');
    const visaSel = document.getElementById("id_visa_type");
    const checklistBox = document.getElementById("checklistContainer");
    const chinaSection = document.getElementById("chinaSection");
    const reviewPanel = document.getElementById("reviewPanel");

    let current = 1;

    function showStep(n) {
        current = n;
        steps.forEach(s => s.classList.toggle("hidden", s.dataset.step != n));
        dots.forEach(d => {
            d.classList.toggle("bg-blue-900", d.dataset.dot == n);
            d.classList.toggle("bg-gray-200", d.dataset.dot != n);
            d.classList.toggle("text-white", d.dataset.dot == n);
        });
        prevBtn.classList.toggle("hidden", n === 1);
        nextBtn.classList.toggle("hidden", n === 6);
        submitBtn.classList.toggle("hidden", n !== 6);
        if (n === 4) loadChecklist();
        if (n === 5) toggleChina();
        if (n === 6) buildReview();
    }

    document.querySelectorAll(".profile-card").forEach(card => {
        card.addEventListener("click", () => {
            document.querySelectorAll(".profile-card").forEach(c => c.classList.remove("border-blue-600", "bg-blue-50"));
            card.classList.add("border-blue-600", "bg-blue-50");
            profileInput.value = card.dataset.profileId;
        });
    });

    countrySel.addEventListener("change", async () => {
        visaSel.innerHTML = '<option value="">Loading...</option>';
        try {
            const res = await fetch("/visa-types/?country=" + encodeURIComponent(countrySel.value));
            const data = await res.json();
            visaSel.innerHTML = '<option value="">Select visa type</option>';
            (data.items || []).forEach(v => {
                const o = document.createElement("option");
                o.value = v.id;
                o.textContent = v.name + " (" + v.category + ")";
                visaSel.appendChild(o);
            });
        } catch { visaSel.innerHTML = '<option value="">Failed</option>'; }
    });

    async function loadChecklist() {
        if (!profileInput.value || !countrySel.value || !categorySel.value || !visaSel.value) {
            checklistBox.innerHTML = '<p class="text-red-600 text-sm">Complete step 2 first.</p>';
            return;
        }
        const params = new URLSearchParams({
            profile: profileInput.value, country: countrySel.value,
            category: categorySel.value, visa_type: visaSel.value,
        });
        checklistBox.innerHTML = '<p class="text-gray-400 text-sm">Loading...</p>';
        try {
            const res = await fetch("/checklist/?" + params);
            const data = await res.json();
            if (!data.items || !data.items.length) {
                checklistBox.innerHTML = '<p class="text-gray-400 text-sm">No requirements for this combination.</p>';
                return;
            }
            checklistBox.innerHTML = "";
            data.items.forEach(item => {
                const badge = item.requirement_type === "mandatory"
                    ? '<span class="text-xs bg-red-100 text-red-700 px-2 py-0.5 rounded">Required</span>'
                    : item.requirement_type === "conditional"
                        ? '<span class="text-xs bg-amber-100 text-amber-800 px-2 py-0.5 rounded">Conditional</span>'
                        : '<span class="text-xs bg-gray-100 text-gray-600 px-2 py-0.5 rounded">Optional</span>';

                const isStructured = item.document_type_slug === "personal-information-form";
                const inputHtml = isStructured
                    ? '<p class="text-xs text-blue-700 italic">Captured in step 5 (China Personal Information).</p>'
                    : '<input type="file" name="file_' + item.id + '" accept="' + item.allowed_extensions + '" class="block text-sm">'
                      + (item.requirement_type === "conditional"
                          ? '<label class="text-xs text-gray-500 mt-1 inline-flex items-center gap-1"><input type="checkbox" name="na_' + item.id + '" value="1"> Not applicable</label>'
                          : '');

                const div = document.createElement("div");
                div.className = "border rounded-lg p-4";
                div.innerHTML =
                    '<div class="flex items-center gap-2 mb-1"><span class="font-medium">' + item.title + '</span>' + badge + '</div>' +
                    '<p class="text-xs text-gray-500 mb-2">' + (item.description || '') + '</p>' +
                    (item.conditional_instructions ? '<p class="text-xs text-amber-700 mb-2">' + item.conditional_instructions + '</p>' : '') +
                    inputHtml;
                checklistBox.appendChild(div);
            });
        } catch {
            checklistBox.innerHTML = '<p class="text-red-600 text-sm">Failed to load.</p>';
        }
    }

    function toggleChina() {
        const sel = countrySel.options[countrySel.selectedIndex];
        const isChina = sel && sel.text === "China";
        chinaSection.classList.toggle("hidden", !isChina);
    }

    function buildReview() {
        const pd = new FormData(form);
        const selectedProfile = document.querySelector(".profile-card.border-blue-600 .font-semibold");
        const rows = [
            ["Profile", selectedProfile ? selectedProfile.textContent : "-"],
            ["Country", countrySel.options[countrySel.selectedIndex]?.text],
            ["Category", categorySel.options[categorySel.selectedIndex]?.text],
            ["Visa type", visaSel.options[visaSel.selectedIndex]?.text],
            ["Name", pd.get("full_name") || "-"],
            ["Email", pd.get("email") || "-"],
            ["Phone", pd.get("phone") || "-"],
            ["Passport", pd.get("passport_number") || "-"],
        ];
        reviewPanel.innerHTML = rows.map(function (r) {
            return '<div class="flex justify-between border-b py-1"><span class="text-gray-500">' + r[0] + '</span><span>' + (r[1] || "") + '</span></div>';
        }).join("");
    }

    nextBtn.addEventListener("click", () => {
        if (current === 1 && !profileInput.value) { alert("Select a profile."); return; }
        if (current === 2 && (!countrySel.value || !categorySel.value || !visaSel.value)) {
            alert("Select country, category, visa type."); return;
        }
        showStep(Math.min(current + 1, 6));
    });
    prevBtn.addEventListener("click", () => showStep(Math.max(current - 1, 1)));
    showStep(1);
})();
JSEOF

# ============================================================ 16. Migrate & seed
echo "=== 13. Running migrations and seed ==="
python manage.py check
python manage.py makemigrations visa_app
python manage.py migrate
python manage.py seed_demo --reset

echo ""
echo "============================================"
echo "SETUP COMPLETE!"
echo "============================================"
echo ""
echo "Next steps:"
echo "  1. source .venv/bin/activate    (if new terminal)"
echo "  2. python manage.py createsuperuser"
echo "  3. python manage.py runserver"
echo ""
echo "Then open http://127.0.0.1:8000/"
