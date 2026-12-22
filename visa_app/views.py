from __future__ import annotations

import io
import json as jsonlib
import logging
import mimetypes
import os
import random
import re
import tempfile
import zipfile
from datetime import date, datetime
from functools import wraps

import requests

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required, user_passes_test
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth.views import LoginView
from django.core.cache import cache
from django.core.exceptions import ObjectDoesNotExist, PermissionDenied
from django.core.paginator import Paginator
from django.db import models, transaction
from django.db.models import Count, Q
from django.http import FileResponse, Http404, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils import translation
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_GET, require_POST

from .forms import (
    ChinaPersonalInformationForm,
    CompanyCreationForm,
    CompanyEditForm,
    DocumentRequirementForm,
    PublicFormLinkForm,
    StaffCreationForm,
    VisaApplicationForm,
)
from .models import (
    ApplicantProfile,
    Application,
    ApplicationDocument,
    ApplicationDocumentRequirement,
    ApplicationNote,
    ApplicationStatusHistory,
    Company,
    CompanyMembership,
    Country,
    DocumentRequirement,
    PublicFormLink,
    SystemSetting,
    VisaCategory,
    VisaType,
)
from .ocr import scan_passport
from .permissions import (
    log_action,
    require_perm,
    tenant_get_or_404,
    tenant_scope_qs,
)
from .security import detect_real_extension, safe_filename

logger = logging.getLogger(__name__)


# ==============================================================
# RATE LIMITING — uses DatabaseCache (get/set)
# ==============================================================


def simple_ratelimit(prefix: str, max_requests: int, window_seconds: int):
    def decorator(view_func):
        @wraps(view_func)
        def _wrapped(request, *args, **kwargs):
            ip = request.META.get("HTTP_X_FORWARDED_FOR", "").split(",")[
                0
            ].strip() or request.META.get("REMOTE_ADDR", "unknown")
            key = f"ratelimit:{prefix}:{ip}"
            count = cache.get(key, 0) or 0
            if count >= max_requests:
                return JsonResponse(
                    {"error": "Too many requests. Please try again later."},
                    status=429,
                )
            cache.set(key, count + 1, timeout=window_seconds)
            return view_func(request, *args, **kwargs)

        return _wrapped

    return decorator


# ==============================================================
# HELPERS
# ==============================================================


def get_user_company(user):
    if hasattr(user, "membership") and user.membership.company:
        return user.membership.company
    return None


def root_required(view_func):
    @wraps(view_func)
    def _wrapped_view(request, *args, **kwargs):
        if not request.user.is_authenticated or not request.user.is_superuser:
            raise PermissionDenied
        return view_func(request, *args, **kwargs)

    return _wrapped_view


staff_required = user_passes_test(lambda u: u.is_authenticated and u.is_staff)


def _get_request_data(request):
    """Return request.POST for form submits and JSON payloads for API requests."""
    content_type = (getattr(request, "content_type", "") or "").lower()
    if "application/json" in content_type:
        try:
            body = request.body.decode("utf-8") if getattr(request, "body", None) else ""
            if not body.strip():
                return {}
            data = jsonlib.loads(body)
            return data if isinstance(data, dict) else {}
        except (TypeError, ValueError, UnicodeDecodeError):
            return {}
    return request.POST.copy()


# ==============================================================
# AUTH
# ==============================================================


class CaseInsensitiveAuthenticationForm(AuthenticationForm):
    def clean(self):
        username = self.cleaned_data.get("username")
        password = self.cleaned_data.get("password")

        if username is None or password is None:
            return self.cleaned_data

        UserModel = get_user_model()
        try:
            user = UserModel.objects.get(username__iexact=username)
        except UserModel.DoesNotExist:
            raise self.get_invalid_login_error()

        if user.check_password(password):
            setattr(user, "backend", "django.contrib.auth.backends.ModelBackend")
            self.confirm_login_allowed(user)
            self.user_cache = user
            return self.cleaned_data

        for variant in (password.lower(), password.upper(), password.title()):
            if variant != password and user.check_password(variant):
                if self.request is not None:
                    self.request.session["password_migration_needed"] = username
                break

        raise self.get_invalid_login_error()


class SecureLoginView(LoginView):
    template_name = "visa_app/admin_login.html"
    redirect_authenticated_user = True
    authentication_form = CaseInsensitiveAuthenticationForm

    def form_invalid(self, form):
        username = self.request.session.pop("password_migration_needed", None)
        return self.render_to_response(
            self.get_context_data(
                form=form,
                password_migration_needed=bool(username),
            )
        )


# ==============================================================
# DOCUMENT REQUIREMENT HELPERS
# ==============================================================


def _get_requirements(
    country,
    category,
    visa_type,
    profile,
    company=None,
    has_children=False,
    is_sponsored=False,
    marital_status="",
):
    """
    Return applicable global and agency-specific document requirements.

    Global requirements are shared across agencies. Agency-specific
    requirements remain isolated to their owning company.
    """
    qs = (
        DocumentRequirement.objects.filter(
            Q(company__isnull=True) | Q(company=company),
            country=country,
            is_active=True,
            visible_to_client=True,
        )
        .exclude(requirement_type="not_applicable")
        .filter(Q(visa_type=visa_type) | Q(visa_type__isnull=True))
        .filter(Q(category=category) | Q(category__isnull=True))
        .filter(
            Q(required_for_profiles__isnull=True)
            | Q(required_for_profiles=profile)
        )
    )

    if not is_sponsored:
        qs = qs.exclude(requires_sponsor=True)

    if not has_children:
        qs = qs.exclude(requires_children=True)

    if marital_status:
        qs = qs.filter(
            Q(requires_marital_status="")
            | Q(requires_marital_status=marital_status)
        )
    else:
        qs = qs.filter(requires_marital_status="")

    return (
        qs.select_related("document_type")
        .distinct()
        .order_by("sort_order", "title")
    )


def _resolve_category_and_visa_type(profile, country):
    """
    Resolve the visa category from the applicant profile configuration.

    A profile without an active default category, or without an active
    visa type for the selected country and category, cannot proceed.
    """
    category = profile.default_category

    if not category or not category.is_active:
        return None, None

    visa_type = VisaType.objects.filter(
        country=country,
        category=category,
        is_active=True,
    ).first()

    return category, visa_type


# ==============================================================
# FILE UPLOAD HELPERS
# ==============================================================


def _validate_upload(file, requirement):
    ext = os.path.splitext(file.name)[1].lower()
    allowed = [
        e.strip().lower()
        for e in (requirement.allowed_extensions or ".pdf,.jpg,.jpeg,.png").split(",")
    ]
    if ext not in allowed:
        return None, f"{requirement.title}: File type {ext} is not allowed."
    if file.size > (requirement.max_file_size_kb or 5120) * 1024:
        return None, f"{requirement.title}: File exceeds size limit."
    head = file.read(16)
    file.seek(0)
    real_ext = detect_real_extension(head, allowed)
    if not real_ext:
        return None, f"{requirement.title}: File is not a genuine PDF or Image."
    return safe_filename(file.name, real_ext), None


def _parse_children(post_data):
    from datetime import datetime as _dt

    out = []
    indexes = sorted(
        {
            int(m.group(1))
            for key in post_data
            if (m := re.match(r"^child_name_(\d+)$", key))
        }
    )
    for i in indexes:
        name = (post_data.get(f"child_name_{i}") or "").strip()
        dob_str = (post_data.get(f"child_dob_{i}") or "").strip()
        nationality = (post_data.get(f"child_nationality_{i}") or "").strip()
        dob = None
        if dob_str:
            try:
                dob = _dt.strptime(dob_str, "%Y-%m-%d").date()
            except ValueError:
                pass
        if name or dob or nationality:
            out.append(
                {
                    "name": name,
                    "dob": dob,
                    "nationality": nationality,
                    "sort_order": len(out),
                }
            )
    return out


# ==============================================================
# PRINT HELPERS
# ==============================================================


def _is_filled(value):
    return value is not None and not (
        isinstance(value, str) and not value.strip()
    ) and not (isinstance(value, (list, dict, tuple, set)) and not value)


def _fmt_date(value):
    return value.strftime("%Y-%m-%d") if value else ""


def _fmt_dt(value):
    return value.strftime("%Y-%m-%d %H:%M") if value else ""


def _print_label(field_name):
    return field_name.replace("_", " ").strip().title()


def _format_print_value(instance, field):
    value = getattr(instance, field.name, None)
    if not _is_filled(value):
        return ""
    display_method = getattr(instance, f"get_{field.name}_display", None)
    if callable(display_method):
        try:
            value = display_method()
        except (AttributeError, TypeError, ValueError):
            pass
    if isinstance(value, datetime):
        return _fmt_dt(value)
    if isinstance(value, date):
        return _fmt_date(value)
    if isinstance(value, bool):
        return "Yes" if value else "No"
    if isinstance(value, (list, tuple, set)):
        return ", ".join(str(i) for i in value)
    if isinstance(value, dict):
        return ", ".join(f"{k}: {v}" for k, v in value.items())
    if field.is_relation and value is not None:
        return str(value)
    return str(value)


def _model_print_rows(instance, excluded_fields=None):
    if not instance:
        return []
    excluded_fields = set(excluded_fields or [])
    rows = []
    for field in instance._meta.concrete_fields:
        if field.name in excluded_fields:
            continue
        if field.name == instance._meta.pk.name:
            continue
        if field.auto_created:
            continue
        if getattr(field, "many_to_many", False):
            continue
        if getattr(field, "one_to_many", False):
            continue
        if field.get_internal_type() == "FileField":
            continue
        try:
            value = _format_print_value(instance, field)
        except (AttributeError, ObjectDoesNotExist, TypeError, ValueError):
            logger.warning("Could not format print field %s", field.name, exc_info=True)
            continue
        if _is_filled(value):
            rows.append((_print_label(field.verbose_name or field.name), value))
    return rows


def _build_print_sections(application):
    sections = []

    def add(title, rows):
        filled = [(l, v) for l, v in rows if _is_filled(v)]
        if filled:
            sections.append({"title": title, "rows": filled})

    add(
        "Application Information",
        [
            ("Reference Number", application.application_number),
            ("Status", application.get_status_display()),
            ("Submitted", _fmt_dt(application.submitted_at)),
            ("Profile", application.profile.name if application.profile else ""),
            ("Destination", application.country.name if application.country else ""),
            ("Category", application.category.name if application.category else ""),
            ("Visa Type", application.visa_type.name if application.visa_type else ""),
        ],
    )
    add(
        "Applicant Information",
        [
            ("Full Name", application.full_name),
            ("Passport Number", application.passport_number),
            ("Phone", application.phone),
            ("Email", application.email),
            ("National ID Number", application.national_id_number),
            ("Gender", application.get_gender_display() if application.gender else ""),
            ("Date of Birth", _fmt_date(application.date_of_birth)),
            ("Father's Name", application.father_name),
            ("Father's Date of Birth", _fmt_date(application.father_dob)),
            ("Mother's Name", application.mother_name),
            ("Mother's Date of Birth", _fmt_date(application.mother_dob)),
        ],
    )
    excluded = {
        "application_number",
        "public_token",
        "status",
        "submitted_at",
        "profile",
        "country",
        "category",
        "visa_type",
        "full_name",
        "passport_number",
        "phone",
        "email",
        "national_id_number",
        "gender",
        "date_of_birth",
        "father_name",
        "father_dob",
        "mother_name",
        "mother_dob",
        "checklist",
        "created_at",
        "updated_at",
        "public_link",
    }
    add(
        "Additional Application Information",
        _model_print_rows(application, excluded_fields=excluded),
    )
    children = getattr(application, "children", None)
    if isinstance(children, (list, tuple)):
        child_rows = []
        for index, child in enumerate(children, start=1):
            if isinstance(child, dict):
                details = [
                    f"{_print_label(key)}: {_fmt_date(value) if isinstance(value, date) else value}"
                    for key, value in child.items()
                    if key != "sort_order" and _is_filled(value)
                ]
                if details:
                    child_rows.append((f"Child {index}", " | ".join(details)))
        add("Children Information", child_rows)
    return sections


def _build_china_print(application):
    try:
        china_info = getattr(application, "china_personal_info", None)
    except ObjectDoesNotExist:
        china_info = None
    if not china_info:
        return None
    excluded = {"id", "application", "created_at", "updated_at"}
    rows = _model_print_rows(china_info, excluded_fields=excluded)
    if not rows:
        return None
    return [{"title": "China Personal Information", "rows": rows}]


# ==============================================================
# PUBLIC PORTAL
# ==============================================================


def welcome_page(request):
    company = (
        Company.objects.filter(is_active=True, status="active")
        .order_by("created_at", "pk")
        .first()
    )
    return render(request, "visa_app/welcome.html", {"company": company})


def _render_apply_form(request, company, public_link=None):
    """
    Shared application form handler used by both /apply/<slug>/ and /f/<token>/.
    """
    form = VisaApplicationForm()
    china_form = ChinaPersonalInformationForm()
    errors = []
    sys_settings = SystemSetting.get_solo(company=company)
    show_docs = sys_settings.show_documents_section
    show_china = sys_settings.show_china_section

    countries_qs = Country.objects.filter(is_active=True)
    if public_link and public_link.countries.exists():
        countries_qs = countries_qs.filter(pk__in=public_link.countries.values("pk"))

    if request.method == "POST":
        form = VisaApplicationForm(request.POST)
        china_form = ChinaPersonalInformationForm(request.POST)
        if form.is_valid():
            country = form.cleaned_data["country"]
            profile = form.cleaned_data["profile"]

            if public_link and not public_link.allows_country(country):
                errors.append("This destination is not available through this link.")

            is_china = (country.slug == "china") and show_china
            category, visa_type = _resolve_category_and_visa_type(profile, country)

            if public_link and category and not public_link.allows_category(category):
                errors.append("This visa category is not available through this link.")

            if not category or not visa_type:
                errors.append(
                    "No visa category/type is available for the selected country."
                )

            china_valid = china_form.is_valid() if is_china else True
            if not china_valid:
                for field, errs in china_form.errors.items():
                    errors.extend([f"China Form - {field}: {e}" for e in errs])

            marital_status = ""
            has_children_bool = False
            is_sponsored_bool = False
            parsed_children = []
            number_of_children = 0
            if is_china:
                marital_status = (
                    china_form.cleaned_data.get("marital_status", "")
                    if china_valid
                    else ""
                )
                has_children_bool = (
                    china_form.cleaned_data.get("has_children") == "yes"
                    if china_valid
                    else False
                )
                if has_children_bool:
                    parsed_children = _parse_children(request.POST)
                    number_of_children = len(parsed_children)

            if not errors:
                phone = form.cleaned_data["phone"]
                if not cache.get(f"otp_verified_{phone}"):
                    errors.append(
                        "Your phone number is not verified. Please try submitting again."
                    )

            requirements = []
            uploads_by_req = {}
            if not errors and show_docs:
                requirements = list(
                    _get_requirements(
                        country,
                        category,
                        visa_type,
                        profile,
                        company,
                        has_children=has_children_bool,
                        is_sponsored=is_sponsored_bool,
                        marital_status=marital_status,
                    )
                )
                for req in requirements:
                    is_structured = (
                        req.document_type
                        and req.document_type.slug == "personal-information-form"
                    )
                    if is_structured:
                        continue
                    files = request.FILES.getlist(f"file_{req.pk}")
                    for file in files:
                        original_name = file.name
                        safe_name, err = _validate_upload(file, req)
                        if err:
                            errors.append(err)
                        else:
                            file.name = safe_name
                            uploads_by_req.setdefault(req.pk, []).append(
                                (file, original_name)
                            )
                for req in requirements:
                    is_structured = (
                        req.document_type
                        and req.document_type.slug == "personal-information-form"
                    )
                    if is_structured:
                        continue
                    if (
                        req.requirement_type == "mandatory"
                        and req.pk not in uploads_by_req
                    ):
                        errors.append(
                            f"{req.title} is required — please upload a file."
                        )

            if not errors:
                with transaction.atomic():
                    application = Application.objects.create(
                        company=company,
                        public_link=public_link,
                        profile=profile,
                        category=category,
                        country=country,
                        visa_type=visa_type,
                        full_name=form.cleaned_data["full_name"],
                        father_name=form.cleaned_data["father_name"],
                        father_dob=form.cleaned_data.get("father_dob"),
                        mother_name=form.cleaned_data["mother_name"],
                        mother_dob=form.cleaned_data.get("mother_dob"),
                        date_of_birth=form.cleaned_data["date_of_birth"],
                        gender=form.cleaned_data["gender"],
                        national_id_number=form.cleaned_data["national_id_number"],
                        passport_number=(form.cleaned_data["passport_number"] or ""),
                        email=(form.cleaned_data["email"] or ""),
                        phone=form.cleaned_data["phone"],
                        marital_status=marital_status,
                        has_children=has_children_bool,
                        number_of_children=number_of_children,
                        is_sponsored=is_sponsored_bool,
                        status="submitted",
                    )
                    if show_docs:
                        for req in requirements:
                            is_structured = (
                                req.document_type
                                and req.document_type.slug
                                == "personal-information-form"
                            )
                            status = (
                                "structured"
                                if is_structured
                                else (
                                    "uploaded"
                                    if req.pk in uploads_by_req
                                    else (
                                        "not_applicable"
                                        if request.POST.get(f"na_{req.pk}") == "1"
                                        else "pending"
                                    )
                                )
                            )
                            snapshot = ApplicationDocumentRequirement.objects.create(
                                application=application,
                                source_requirement=req,
                                document_type=req.document_type,
                                title=req.title,
                                description=req.description,
                                is_required=(req.requirement_type == "mandatory"),
                                is_conditional=(req.requirement_type == "conditional"),
                                conditional_instructions=req.conditional_instructions,
                                sort_order=req.sort_order,
                                status=status,
                            )
                            if req.pk in uploads_by_req:
                                for file_obj, original_name in uploads_by_req[req.pk]:
                                    ApplicationDocument.objects.create(
                                        application=application,
                                        requirement=req,
                                        requirement_snapshot=snapshot,
                                        document_name=req.title,
                                        original_filename=original_name,
                                        file=file_obj,
                                        validation_status="valid",
                                    )
                    if is_china:
                        china_form.to_models(application, request.POST)
                    application.checklist = application.generate_document_checklist()
                    application.save(update_fields=["checklist"])
                    ApplicationStatusHistory.objects.create(
                        application=application,
                        previous_status="",
                        new_status="submitted",
                        note="Application submitted.",
                    )
                    if public_link:
                        PublicFormLink.objects.filter(pk=public_link.pk).update(
                            submission_count=models.F("submission_count") + 1
                        )
                cache.delete(f"otp_verified_{form.cleaned_data['phone']}")
                if public_link:
                    return redirect(
                        "visa_confirmation_via_link",
                        token=public_link.token,
                        app_token=application.public_token,
                    )
                return redirect(
                    "visa_confirmation",
                    company_slug=company.slug,
                    token=application.public_token,
                )
        else:
            for field, errs in form.errors.items():
                errors.extend([f"{field}: {e}" for e in errs])

    return render(
        request,
        "visa_app/apply.html",
        {
            "form": form,
            "china_form": china_form,
            "company": company,
            "countries": countries_qs,
            "categories": VisaCategory.objects.filter(is_active=True),
            "profiles": ApplicantProfile.objects.filter(is_active=True),
            "errors": errors,
            "show_docs": show_docs,
            "show_china": show_china,
            "custom_form_notice": sys_settings.custom_form_notice,
            "public_link": public_link,
            "preview_mode": False,
        },
    )


def apply_home(request, company_slug):
    """
    Render the agency's default application form at the readable agency URL.

    The token URL remains available for existing secure/shared links, but new
    visitors keep the meaningful ``/apply/<agency-slug>/`` address in the
    browser instead of being redirected to an opaque token.
    """
    company = get_object_or_404(
        Company, slug=company_slug, is_active=True, status="active"
    )
    if company.default_public_link:
        if not company.default_public_link.is_valid():
            raise Http404()
        return _render_apply_form(
            request, company, public_link=company.default_public_link
        )
    return _render_apply_form(request, company, public_link=None)


def apply_via_link(request, token):
    """New entry: /f/<token>/."""
    link = get_object_or_404(PublicFormLink, token=token)
    if not link.is_valid():
        raise Http404()
    return _render_apply_form(request, link.company, public_link=link)


def track_application(request, company_slug):
    company = get_object_or_404(
        Company, slug=company_slug, is_active=True, status="active"
    )
    application, error = None, None
    if request.method == "POST":
        app_num = request.POST.get("application_number", "").strip().upper()
        try:
            application = Application.objects.get(
                application_number=app_num, company=company
            )
        except Application.DoesNotExist:
            error = "Application not found."
    return render(
        request,
        "visa_app/track.html",
        {
            "application": application,
            "error": error,
            "company": company,
        },
    )


def track_via_link(request, token):
    link = get_object_or_404(PublicFormLink, token=token)
    if not link.is_valid():
        raise Http404()
    company = link.company
    application, error = None, None
    if request.method == "POST":
        app_num = request.POST.get("application_number", "").strip().upper()
        try:
            application = Application.objects.get(
                application_number=app_num, company=company
            )
        except Application.DoesNotExist:
            error = "Application not found."
    return render(
        request,
        "visa_app/track.html",
        {
            "application": application,
            "error": error,
            "company": company,
            "public_link": link,
        },
    )


def confirmation(request, company_slug, token):
    company = get_object_or_404(Company, slug=company_slug, is_active=True)
    application = get_object_or_404(Application, public_token=token, company=company)
    setting = SystemSetting.get_solo(company=company)
    return render(
        request,
        "visa_app/confirmation.html",
        {
            "application": application,
            "company": company,
            "custom_confirmation_notice": setting.custom_confirmation_notice,
        },
    )


def confirm_via_link(request, token, app_token):
    link = get_object_or_404(PublicFormLink, token=token)
    company = link.company
    application = get_object_or_404(
        Application, public_token=app_token, company=company
    )
    setting = SystemSetting.get_solo(company=company)
    return render(
        request,
        "visa_app/confirmation.html",
        {
            "application": application,
            "company": company,
            "public_link": link,
            "custom_confirmation_notice": setting.custom_confirmation_notice,
        },
    )


# ==============================================================
# APIs & OTP
# ==============================================================


@require_GET
def visa_types_json(request, company_slug):
    get_object_or_404(Company, slug=company_slug, is_active=True)
    qs = VisaType.objects.filter(is_active=True).select_related("category")
    if request.GET.get("country"):
        qs = qs.filter(country_id=request.GET["country"])
    return JsonResponse(
        {
            "items": [
                {
                    "id": vt.pk,
                    "name": vt.name,
                    "category": vt.category.name,
                    "category_slug": vt.category.slug,
                }
                for vt in qs.order_by("name")
            ]
        }
    )


@require_GET
def checklist_json(request, company_slug):
    company = get_object_or_404(Company, slug=company_slug, is_active=True)
    profile_id = request.GET.get("profile")
    country_id = request.GET.get("country")
    if not profile_id or not country_id:
        return JsonResponse({"error": "profile and country are required"}, status=400)
    try:
        profile = ApplicantProfile.objects.get(pk=profile_id, is_active=True)
        country = Country.objects.get(pk=country_id, is_active=True)
    except (ApplicantProfile.DoesNotExist, Country.DoesNotExist, TypeError, ValueError):
        return JsonResponse({"error": "Invalid"}, status=400)
    category, visa_type = _resolve_category_and_visa_type(profile, country)
    if not category or not visa_type:
        return JsonResponse({"items": []}, status=200)
    reqs = _get_requirements(country, category, visa_type, profile, company)
    return JsonResponse(
        {
            "items": [
                {
                    "id": r.pk,
                    "title": r.title,
                    "description": r.description,
                    "requirement_type": r.requirement_type,
                    "conditional_instructions": r.conditional_instructions,
                    "allowed_extensions": r.allowed_extensions,
                    "max_file_size_kb": r.max_file_size_kb,
                    "document_type_slug": (
                        r.document_type.slug if r.document_type else ""
                    ),
                    "document_group": (
                        r.document_type.document_group
                        if r.document_type
                        else "additional"
                    ),
                }
                for r in reqs
            ]
        }
    )


@require_POST
@simple_ratelimit("send_otp", max_requests=5, window_seconds=60)
def send_otp(request):
    data = _get_request_data(request)
    phone = str(data.get("phone") or request.POST.get("phone", "")).strip()
    
    if not phone:
        return JsonResponse({"error": "Phone number is required."}, status=400)
    if not re.fullmatch(r"01[3-9]\d{8}", phone):
        return JsonResponse({"error": "Invalid Bangladesh phone number."}, status=400)
    
    otp = str(random.randint(100000, 999999))
    cache.set(f"otp_{phone}", otp, timeout=300)
    
    api_key = settings.IGL_API_KEY
    sender_id = settings.IGL_SENDER_ID
    
    print(f"\n{'='*40}\n🔥 [TESTING MODE] OTP FOR {phone} IS: {otp}\n{'='*40}\n")
    
    
    if settings.DEBUG and not api_key:
        print(f"\n{'='*40}\n🔥 DEV MODE OTP FOR {phone} IS: {otp}\n{'='*40}\n")
        return JsonResponse({
            "ok": True,
            "debug": True,
            "otp": otp,
            "sms_sent": False,
            "sms_error": "Dev Mode (No API Key configured)"
        })

    formatted_phone = f"88{phone}" if phone.startswith("01") else phone
    message = f"Your Visa Application OTP code is: {otp}. Valid for 5 minutes."
    
    params = {
        "api_key": api_key,
        "contacts": formatted_phone,
        "senderid": sender_id,
        "msg": message,
    }
    
    try:
        response = requests.get(settings.IGL_SMS_URL, params=params, timeout=10)
        res_text = response.text.strip()
        
        if response.status_code == 200 and "error" not in res_text.lower():
            return JsonResponse({"ok": True, "sms_sent": True})
        else:
            logger.error("IGL SMS Gateway Error: %s", res_text)
            if settings.DEBUG:
                print(f"\n{'='*40}\n🔥 FALLBACK OTP FOR {phone} IS: {otp}\nGateway response: {res_text}\n{'='*40}\n")
                return JsonResponse({
                    "ok": True, 
                    "debug": True, 
                    "otp": otp, 
                    "sms_sent": False, 
                    "sms_error": res_text
                })
            return JsonResponse({"error": "Failed to send SMS message."}, status=500)
            
    except Exception:
        logger.exception("IGL SMS connection error")
        if settings.DEBUG:
            print(f"\n{'='*40}\n🔥 EXCEPTION FALLBACK OTP FOR {phone} IS: {otp}\n{'='*40}\n")
            return JsonResponse({"ok": True, "debug": True, "otp": otp, "sms_sent": False})
        return JsonResponse({"error": "SMS gateway connection error."}, status=500)

@require_POST
@simple_ratelimit("verify_otp", max_requests=20, window_seconds=60)
def verify_otp(request):
    phone = request.POST.get("phone", "").strip()
    otp = request.POST.get("otp", "").strip()
    cached_otp = cache.get(f"otp_{phone}")
    if not cached_otp:
        return JsonResponse({"error": "OTP expired or not sent."}, status=400)
    if otp != cached_otp:
        return JsonResponse({"error": "Incorrect OTP."}, status=400)
    cache.set(f"otp_verified_{phone}", True, timeout=900)
    cache.delete(f"otp_{phone}")
    return JsonResponse({"ok": True})


@require_GET
def check_otp(request):
    phone = request.GET.get("phone", "").strip()
    return JsonResponse(
        {"verified": bool(cache.get(f"otp_verified_{phone}")), "phone": phone}
    )


@require_POST
@simple_ratelimit("ocr_scan", max_requests=10, window_seconds=60)
def ocr_scan_api(request):
    if "file" not in request.FILES:
        return JsonResponse({"error": "No file uploaded."}, status=400)
    uploaded_file = request.FILES["file"]
    try:
        ext = os.path.splitext(uploaded_file.name)[1].lower()
        with tempfile.NamedTemporaryFile(delete=False, suffix=ext) as temp_file:
            for chunk in uploaded_file.chunks():
                temp_file.write(chunk)
            temp_file_path = temp_file.name
        data = scan_passport(temp_file_path)
        os.unlink(temp_file_path)
        if data and any(data.values()):
            return JsonResponse({"success": True, "data": data})
        return JsonResponse({"error": "Could not read MRZ."}, status=400)
    except (OSError, RuntimeError, TypeError, ValueError) as e:
        return JsonResponse({"error": str(e)}, status=500)


# ==============================================================
# ADMIN PANEL
# ==============================================================


@login_required
@staff_required
def agency_dashboard(request):
    company = get_user_company(request.user)
    sys_settings = SystemSetting.get_solo(company=company)
    base = tenant_scope_qs(Application.objects.all(), request.user)
    qs = (
        base.select_related("profile", "country", "category", "visa_type")
        .annotate(doc_count=Count("documents", distinct=True))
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
            | Q(email__icontains=q)
        )
    if status:
        qs = qs.filter(status=status)
    if country_id:
        qs = qs.filter(country_id=country_id)
    if profile_id:
        qs = qs.filter(profile_id=profile_id)
    metrics = {
        "total": base.count(),
        "submitted": base.filter(status="submitted").count(),
        "under_review": base.filter(status="under_review").count(),
        "needs_action": base.filter(status="needs_action").count(),
        "approved": base.filter(status="approved").count(),
        "rejected": base.filter(status="rejected").count(),
        "archived": base.filter(status="archived").count(),
    }
    metrics.update(
        {
            "this_month": 0,
            "last_month": 0,
            "growth": 0,
            "conversion_rate": 0,
            "avg_processing_days": 0,
            "total_documents": ApplicationDocument.objects.count(),
        }
    )
    return render(
        request,
        "admin_panel/dashboard.html",
        {
            "applications": qs[:200],
            "metrics": metrics,
            "status_choices": Application.STATUS_CHOICES,
            "filters": {
                "q": q,
                "status": status,
                "country": country_id,
                "profile": profile_id,
            },
            "countries": Country.objects.filter(is_active=True).order_by(
                "sort_order", "name"
            ),
            "profiles": ApplicantProfile.objects.filter(is_active=True).order_by(
                "name"
            ),
            "chart_labels": "[]",
            "chart_values": "[]",
            "country_labels": "[]",
            "country_values": "[]",
            "recent_activities": [],
            "show_documents": sys_settings.show_documents_section,
            "show_china": sys_settings.show_china_section,
            "company": company,
        },
    )


@login_required
@staff_required
def application_list(request):
    base = tenant_scope_qs(Application.objects.all(), request.user)
    qs = (
        base.select_related("profile", "country", "category", "visa_type")
        .annotate(doc_count=Count("documents", distinct=True))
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
            | Q(email__icontains=q)
        )
    if status:
        qs = qs.filter(status=status)
    if country_id:
        qs = qs.filter(country_id=country_id)
    if profile_id:
        qs = qs.filter(profile_id=profile_id)
    return render(
        request,
        "admin_panel/application_list.html",
        {
            "applications": qs[:300],
            "status_choices": Application.STATUS_CHOICES,
            "filters": {
                "q": q,
                "status": status,
                "country": country_id,
                "profile": profile_id,
            },
            "countries": Country.objects.filter(is_active=True).order_by(
                "sort_order", "name"
            ),
            "profiles": ApplicantProfile.objects.filter(is_active=True).order_by(
                "name"
            ),
        },
    )


@login_required
@staff_required
def manage_clients(request):
    """Show a tenant-scoped directory of applicants grouped by phone number."""
    query = request.GET.get("q", "").strip()
    applications = tenant_scope_qs(
        Application.objects.all(), request.user
    ).order_by("-submitted_at").values(
        "full_name", "phone", "email", "passport_number"
    )
    if query:
        applications = applications.filter(
            Q(full_name__icontains=query)
            | Q(phone__icontains=query)
            | Q(passport_number__icontains=query)
            | Q(email__icontains=query)
        )

    clients = {}
    for application in applications:
        phone = application["phone"]
        if phone not in clients:
            clients[phone] = {
                **application,
                "total_applications": 0,
            }
        clients[phone]["total_applications"] += 1

    return render(
        request,
        "admin_panel/manage_clients.html",
        {
            "clients": clients.values(),
            "company": get_user_company(request.user),
            "q": query,
        },
    )


@login_required
@staff_required
def client_detail(request, phone):
    """Show one client's tenant-scoped application history."""
    applications = tenant_scope_qs(
        Application.objects.select_related("country", "visa_type"), request.user
    ).filter(phone=phone).order_by("-submitted_at")
    first_application = applications.first()
    if first_application is None:
        raise Http404()

    return render(
        request,
        "admin_panel/client_detail.html",
        {
            "applications": applications,
            "client_info": {
                "name": first_application.full_name,
                "phone": first_application.phone,
                "email": first_application.email,
                "passport": first_application.passport_number,
            },
            "company": get_user_company(request.user),
        },
    )


@login_required
@staff_required
def application_detail(request, application_id):
    application = tenant_get_or_404(request.user, Application, pk=application_id)
    if request.user.is_superuser:
        log_action(
            request.user,
            application.company,
            "superuser.view_application",
            target=application,
            request=request,
        )
    snapshots = list(
        ApplicationDocumentRequirement.objects.filter(application=application)
        .select_related("document_type", "source_requirement")
        .prefetch_related("documents")
    )
    china_info = getattr(application, "china_personal_info", None)
    if request.method == "POST":
        action = request.POST.get("action")
        if action == "update_status":
            new_status = request.POST.get("status", "")
            status_note = request.POST.get("status_note", "").strip()
            if (
                new_status in dict(Application.STATUS_CHOICES)
                and new_status != application.status
            ):
                previous = application.status
                application.status = new_status
                application.reviewed_by = request.user
                application.save(
                    update_fields=["status", "reviewed_by", "last_updated"]
                )
                ApplicationStatusHistory.objects.create(
                    application=application,
                    previous_status=previous,
                    new_status=new_status,
                    changed_by=request.user,
                    note=status_note,
                )
                log_action(
                    request.user,
                    application.company,
                    "application.status_changed",
                    target=application,
                    metadata={"from": previous, "to": new_status, "note": status_note},
                    request=request,
                )
                messages.success(request, f"Status updated to {new_status}.")
            return redirect("visa_application_detail", application_id=application.pk)
        if action == "add_note":
            content = request.POST.get("note", "").strip()
            if content:
                ApplicationNote.objects.create(
                    application=application, author=request.user, content=content
                )
                messages.success(request, "Note added.")
            return redirect("visa_application_detail", application_id=application.pk)
    return render(
        request,
        "admin_panel/application_detail.html",
        {
            "application": application,
            "snapshots": snapshots,
            "china_info": china_info,
            "status_choices": Application.STATUS_CHOICES,
            "history": ApplicationStatusHistory.objects.filter(
                application=application
            ).select_related("changed_by"),
            "notes": ApplicationNote.objects.filter(application=application).select_related(
                "author"
            ),
            "sections": _build_print_sections(application),
            "china_sections": _build_china_print(application),
        },
    )


@login_required
@staff_required
def application_print(request, application_id):
    application = tenant_get_or_404(request.user, Application, pk=application_id)
    if request.user.is_superuser:
        log_action(
            request.user,
            application.company,
            "superuser.print_application",
            target=application,
            request=request,
        )
    snapshots = list(
        ApplicationDocumentRequirement.objects.filter(application=application)
        .select_related("document_type", "source_requirement")
        .prefetch_related("documents")
    )
    return render(
        request,
        "visa_app/application_print.html",
        {
            "application": application,
            "sections": _build_print_sections(application),
            "china_sections": _build_china_print(application),
            "snapshots": snapshots,
        },
    )


@login_required
@staff_required
def secure_document_download(request, document_id):
    doc = tenant_get_or_404(
        request.user,
        ApplicationDocument,
        company_field="application__company",
        pk=document_id,
    )
    if request.user.is_superuser:
        log_action(
            request.user,
            doc.application.company,
            "superuser.download_document",
            target=doc,
            metadata={"filename": doc.original_filename},
            request=request,
        )
    if not doc.file:
        raise Http404()
    try:
        file_handle = doc.file.open("rb")
    except FileNotFoundError:
        raise Http404()
    mime, _ = mimetypes.guess_type(doc.file.name)
    return FileResponse(
        file_handle,
        as_attachment=True,
        filename=doc.original_filename or os.path.basename(doc.file.name),
        content_type=mime or "application/octet-stream",
    )


@login_required
@staff_required
def download_all_documents(request, application_id):
    application = tenant_get_or_404(request.user, Application, pk=application_id)
    if request.user.is_superuser:
        log_action(
            request.user,
            application.company,
            "superuser.download_all_documents",
            target=application,
            request=request,
        )
    docs = ApplicationDocument.objects.filter(application=application)
    if not docs.exists():
        messages.warning(request, "No documents uploaded yet.")
        return redirect("visa_application_detail", application_id=application.pk)
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as zip_file:
        for doc in docs:
            if doc.file:
                try:
                    with doc.file.open("rb") as file_handle:
                        zip_file.writestr(
                            f"{os.path.basename(doc.document_name)}/"
                            f"{os.path.basename(doc.original_filename or doc.file.name)}",
                            file_handle.read(),
                        )
                except Exception:
                    logger.exception("Could not add doc %s to ZIP.", doc.pk)
    buffer.seek(0)
    response = HttpResponse(buffer.getvalue(), content_type="application/zip")
    response["Content-Disposition"] = (
        f'attachment; filename="{application.application_number}_documents.zip"'
    )
    return response


@login_required
@staff_required
def manage_checklist(request):
    company = get_user_company(request.user)

    requirements = DocumentRequirement.objects.all()

    if not request.user.is_superuser:
        if not company:
            raise PermissionDenied("No company membership")

        requirements = requirements.filter(
            Q(company__isnull=True) | Q(company=company)
        )

    requirements = (
        requirements
        .select_related(
            "company",
            "country",
            "visa_type",
            "category",
            "document_type",
        )
        .prefetch_related("required_for_profiles")
        .order_by("country__name", "sort_order", "title")
    )

    page_obj = Paginator(requirements, 50).get_page(
        request.GET.get("page")
    )

    return render(
        request,
        "visa_app/manage_checklist.html",
        {
            "requirements": page_obj,
            "current_company": company,
            "is_root_admin": request.user.is_superuser,
        },
    )

@login_required
@staff_required
@require_perm("visa_app.change_documentrequirement")
def edit_requirement(request, requirement_id=None):
    company = get_user_company(request.user)
    if requirement_id:
        instance = tenant_get_or_404(
            request.user, DocumentRequirement, pk=requirement_id
        )
    else:
        instance = None
    if request.method == "POST":
        form = DocumentRequirementForm(request.POST, instance=instance)
        if form.is_valid():
            req = form.save(commit=False)
            if not instance and company:
                req.company = company
            req.save()
            form.save_m2m()
            messages.success(request, "Requirement saved.")
            return redirect("manage_checklist")
    else:
        form = DocumentRequirementForm(instance=instance)
    return render(
        request,
        "visa_app/edit_requirement.html",
        {
            "form": form,
            "is_edit": instance is not None,
        },
    )


@login_required
@staff_required
@require_perm("visa_app.delete_documentrequirement")
def confirm_delete_requirement(request, requirement_id):
    requirement = tenant_get_or_404(
        request.user,
        DocumentRequirement,
        pk=requirement_id,
    )
    return render(
        request,
        "visa_app/confirm_delete_requirement.html",
        {"requirement": requirement},
    )


@login_required
@staff_required
@require_perm("visa_app.delete_documentrequirement")
@require_POST
def delete_requirement(request, requirement_id):
    requirement = tenant_get_or_404(
        request.user,
        DocumentRequirement,
        pk=requirement_id,
    )

    requirement_id_value = requirement.pk
    requirement_title = requirement.title
    company = requirement.company

    log_action(
        request.user,
        company,
        "delete_document_requirement",
        target=requirement,
        metadata={
            "requirement_id": requirement_id_value,
            "title": requirement_title,
        },
        request=request,
    )

    requirement.delete()

    messages.success(
        request,
        f'Document requirement "{requirement_title}" was deleted.',
    )
    return redirect("manage_checklist")


@login_required
@staff_required
def toggle_documents_section(request):
    company = get_user_company(request.user)
    setting = SystemSetting.get_solo(company=company)
    setting.show_documents_section = not setting.show_documents_section
    setting.save()
    messages.success(
        request,
        f"Document upload section is now {'ON' if setting.show_documents_section else 'OFF'}.",
    )
    return redirect("agency_dashboard")


@login_required
@staff_required
def frontend_settings(request):
    company = get_user_company(request.user)
    setting = SystemSetting.get_solo(company=company)
    if request.method == "POST":
        setting.show_documents_section = "show_documents_section" in request.POST
        setting.show_china_section = "show_china_section" in request.POST
        setting.custom_form_notice = request.POST.get("custom_form_notice", "").strip()
        setting.custom_confirmation_notice = request.POST.get(
            "custom_confirmation_notice", ""
        ).strip()
        setting.save()
        messages.success(request, "Frontend settings updated successfully.")
        return redirect("frontend_settings")
    return render(request, "admin_panel/frontend_settings.html", {"setting": setting})


def switch_language_redirect(request, lang):
    valid_codes = [code for code, _ in settings.LANGUAGES]
    next_url = request.GET.get("next") or request.META.get("HTTP_REFERER") or "/"
    if not url_has_allowed_host_and_scheme(
        next_url, allowed_hosts={request.get_host()}, require_https=request.is_secure()
    ):
        next_url = "/"
        
    response = redirect(next_url)
    if lang in valid_codes:
        translation.activate(lang)
        response.set_cookie(
            settings.LANGUAGE_COOKIE_NAME,
            lang,
            max_age=365 * 24 * 60 * 60,
            path="/",  # Crucial: Makes the language cookie apply globally across all app paths
            samesite="Lax",
            httponly=False,
        )
    return response


@login_required
@staff_required
def django_admin_embed(request):
    return render(request, "admin_panel/embed_admin.html")


# ==============================================================
# ROOT ADMIN VIEWS
# ==============================================================


@login_required
@root_required
def manage_companies(request):
    companies = Company.objects.all().order_by("-created_at")
    return render(
        request, "admin_panel/manage_companies.html", {"companies": companies}
    )


@login_required
@root_required
def create_company(request):
    if request.method == "POST":
        form = CompanyCreationForm(request.POST)
        if form.is_valid():
            company, user, temp_password = form.save()
            log_action(
                request.user,
                company,
                "company.created",
                target=company,
                metadata={"admin_username": user.username},
                request=request,
            )
            return render(
                request,
                "admin_panel/company_created.html",
                {
                    "company": company,
                    "username": user.username,
                    "password": temp_password,
                },
            )
    else:
        form = CompanyCreationForm()
    return render(request, "admin_panel/create_company.html", {"form": form})


# ==============================================================
# STAGE 2: COMPANY MANAGEMENT
# ==============================================================


def _can_view_company(user, company):
    if user.is_superuser:
        return True
    user_company = get_user_company(user)
    if not user_company:
        return False
    return user_company.id == company.id


def _can_edit_company(user, company):
    if user.is_superuser:
        return True
    user_company = get_user_company(user)
    if not user_company or user_company.id != company.id:
        return False
    return hasattr(user, "membership") and user.membership.role == "admin"


@login_required
@staff_required
@require_perm("visa_app.view_company")
def company_detail(request, slug):
    company = get_object_or_404(Company, slug=slug)
    if not _can_view_company(request.user, company):
        raise PermissionDenied("You do not have access to this company.")

    member_count = CompanyMembership.objects.filter(company=company).count()
    app_count = Application.objects.filter(company=company).count()
    app_by_status = {
        s: Application.objects.filter(company=company, status=s).count()
        for s, _ in Application.STATUS_CHOICES
    }
    requirements_count = DocumentRequirement.objects.filter(company=company).count()

    return render(
        request,
        "admin_panel/company_detail.html",
        {
            "company": company,
            "member_count": member_count,
            "app_count": app_count,
            "app_by_status": app_by_status,
            "requirements_count": requirements_count,
            "can_edit": _can_edit_company(request.user, company),
            "is_root": request.user.is_superuser,
        },
    )


@login_required
@staff_required
@require_perm("visa_app.change_company")
def edit_company(request, slug):
    company = get_object_or_404(Company, slug=slug)
    if not _can_edit_company(request.user, company):
        raise PermissionDenied("You cannot edit this company.")

    if request.method == "POST":
        form = CompanyEditForm(request.POST, request.FILES, instance=company)
        if form.is_valid():
            form.save()
            log_action(
                request.user,
                company,
                "company.updated",
                target=company,
                request=request,
            )
            messages.success(request, f"Company '{company.name}' updated successfully.")
            return redirect("company_detail", slug=company.slug)
    else:
        form = CompanyEditForm(instance=company)

    return render(
        request,
        "admin_panel/edit_company.html",
        {
            "form": form,
            "company": company,
        },
    )


@login_required
@root_required
@require_POST
def suspend_company(request, slug):
    company = get_object_or_404(Company, slug=slug)
    reason = request.POST.get("reason", "").strip()
    company.status = "suspended"
    company.suspended_at = timezone.now()
    company.suspension_reason = reason
    company.save()
    log_action(
        request.user,
        company,
        "company.suspended",
        target=company,
        metadata={"reason": reason},
        request=request,
    )
    messages.success(request, f"Company '{company.name}' suspended.")
    return redirect("company_detail", slug=company.slug)


@login_required
@root_required
@require_POST
def activate_company(request, slug):
    company = get_object_or_404(Company, slug=slug)
    company.status = "active"
    company.suspended_at = None
    company.suspension_reason = ""
    company.save()
    log_action(
        request.user, company, "company.activated", target=company, request=request
    )
    messages.success(request, f"Company '{company.name}' activated.")
    return redirect("company_detail", slug=company.slug)


@login_required
@root_required
@require_POST
def archive_company(request, slug):
    company = get_object_or_404(Company, slug=slug)
    company.status = "archived"
    company.archived_at = timezone.now()
    company.save()
    log_action(
        request.user, company, "company.archived", target=company, request=request
    )
    messages.success(request, f"Company '{company.name}' archived.")
    return redirect("company_detail", slug=company.slug)


@login_required
@staff_required
@require_perm("visa_app.view_company")
def company_stats(request, slug):
    company = get_object_or_404(Company, slug=slug)
    if not _can_view_company(request.user, company):
        raise PermissionDenied

    by_status = (
        Application.objects.filter(company=company)
        .values("status")
        .annotate(n=Count("id"))
        .order_by("status")
    )
    by_country = (
        Application.objects.filter(company=company)
        .values("country__name")
        .annotate(n=Count("id"))
        .order_by("-n")[:10]
    )
    by_profile = (
        Application.objects.filter(company=company)
        .values("profile__name")
        .annotate(n=Count("id"))
        .order_by("-n")
    )

    return render(
        request,
        "admin_panel/company_detail.html",
        {
            "company": company,
            "stats_mode": True,
            "by_status": list(by_status),
            "by_country": list(by_country),
            "by_profile": list(by_profile),
            "can_edit": _can_edit_company(request.user, company),
            "is_root": request.user.is_superuser,
        },
    )


# ==============================================================
# STAFF MANAGEMENT
# ==============================================================


@login_required
@staff_required
@require_perm("visa_app.change_companymembership")
def manage_staff(request):
    company = get_user_company(request.user)
    is_admin = request.user.is_superuser or (
        hasattr(request.user, "membership") and request.user.membership.role == "admin"
    )
    if not is_admin:
        raise PermissionDenied("Only Company Admins can manage staff.")
    if company:
        memberships = CompanyMembership.objects.filter(company=company).select_related(
            "user"
        )
    else:
        memberships = CompanyMembership.objects.all().select_related("user", "company")
    return render(
        request,
        "admin_panel/manage_staff.html",
        {
            "memberships": memberships,
            "company": company,
        },
    )


@login_required
@staff_required
@require_perm("visa_app.change_companymembership")
def create_staff(request):
    company = get_user_company(request.user)
    is_admin = request.user.is_superuser or (
        hasattr(request.user, "membership") and request.user.membership.role == "admin"
    )
    if not is_admin:
        raise PermissionDenied("Only Company Admins can create staff.")
    if not company:
        messages.error(
            request,
            "Root Admin cannot create staff directly. Please use the Django Admin to assign staff to a specific company.",
        )
        return redirect("manage_staff")
    if request.method == "POST":
        form = StaffCreationForm(request.POST)
        if form.is_valid():
            user, temp_password = form.save(company=company)
            log_action(
                request.user,
                company,
                "staff.created",
                target=user,
                metadata={"username": user.username},
                request=request,
            )
            return render(
                request,
                "admin_panel/staff_created.html",
                {
                    "staff": user,
                    "password": temp_password,
                    "company": company,
                },
            )
    else:
        form = StaffCreationForm()
    return render(request, "admin_panel/create_staff.html", {"form": form})


# ==============================================================
# STAGE 4: PUBLIC LINK MANAGEMENT
# ==============================================================


def _visible_links_qs(user):
    if user.is_superuser:
        return PublicFormLink.objects.all().select_related("company")
    company = get_user_company(user)
    if not company:
        raise PermissionDenied("No company membership")
    return PublicFormLink.objects.filter(company=company).select_related("company")


@login_required
@staff_required
@require_perm("visa_app.view_publicformlink")
def manage_public_links(request):
    links = _visible_links_qs(request.user).order_by("-created_at")
    return render(
        request,
        "admin_panel/manage_public_links.html",
        {
            "links": links,
            "company": get_user_company(request.user),
        },
    )


@login_required
@staff_required
@require_perm("visa_app.add_publicformlink")
def create_public_link(request):
    company = get_user_company(request.user)
    if not company and not request.user.is_superuser:
        raise PermissionDenied("No company membership")

    if request.method == "POST":
        form = PublicFormLinkForm(request.POST)
        if form.is_valid():
            link = form.save(commit=False)
            link.company = company if company else Company.objects.first()
            link.created_by = request.user
            link.save()
            form.save_m2m()
            log_action(
                request.user,
                link.company,
                "public_link.created",
                target=link,
                metadata={"title": link.title},
                request=request,
            )
            messages.success(request, f"Public link '{link.title}' created.")
            return redirect("manage_public_links")
    else:
        form = PublicFormLinkForm()

    return render(
        request,
        "admin_panel/edit_public_link.html",
        {
            "form": form,
            "is_edit": False,
            "company": company,
        },
    )


@login_required
@staff_required
@require_perm("visa_app.change_publicformlink")
def edit_public_link(request, link_id):
    link = get_object_or_404(PublicFormLink, pk=link_id)
    if not request.user.is_superuser:
        company = get_user_company(request.user)
        if not company or link.company.pk != company.pk:
            raise PermissionDenied

    if request.method == "POST":
        form = PublicFormLinkForm(request.POST, instance=link)
        if form.is_valid():
            form.save()
            log_action(
                request.user,
                link.company,
                "public_link.updated",
                target=link,
                request=request,
            )
            messages.success(request, f"Link '{link.title}' updated.")
            return redirect("manage_public_links")
    else:
        form = PublicFormLinkForm(instance=link)

    return render(
        request,
        "admin_panel/edit_public_link.html",
        {
            "form": form,
            "link": link,
            "is_edit": True,
            "company": link.company,
        },
    )


@login_required
@staff_required
@require_perm("visa_app.change_publicformlink")
@require_POST
def toggle_public_link(request, link_id):
    link = get_object_or_404(PublicFormLink, pk=link_id)
    if not request.user.is_superuser:
        company = get_user_company(request.user)
        if not company or link.company.pk != company.pk:
            raise PermissionDenied
    link.is_active = not link.is_active
    link.save(update_fields=["is_active"])
    log_action(
        request.user,
        link.company,
        "public_link.activated" if link.is_active else "public_link.deactivated",
        target=link,
        request=request,
    )
    messages.success(
        request,
        f"Link '{link.title}' {'activated' if link.is_active else 'deactivated'}.",
    )
    return redirect("manage_public_links")


@login_required
@staff_required
def public_link_qr(request, link_id):
    link = get_object_or_404(PublicFormLink, pk=link_id)
    if not request.user.is_superuser:
        company = get_user_company(request.user)
        if not company or link.company.pk != company.id:
            raise PermissionDenied

    try:
        import qrcode
        url = request.build_absolute_uri(f"/f/{link.token}/")
        qr = qrcode.QRCode(version=4, box_size=10, border=2)
        qr.add_data(url)
        qr.make(fit=True)
        img = qr.make_image(fill_color="black", back_color="white")
        buffer = io.BytesIO()
        img.save(buffer, "PNG")
        buffer.seek(0)
        response = HttpResponse(buffer.getvalue(), content_type="image/png")
        response["Content-Disposition"] = f'inline; filename="qr-{link.token[:8]}.png"'
        return response
    except ImportError:
        raise Http404("QR library not installed")


@login_required
@staff_required
def public_link_preview(request, link_id):
    link = get_object_or_404(PublicFormLink, pk=link_id)
    if not request.user.is_superuser:
        company = get_user_company(request.user)
        if not company or link.company.pk != company.pk:
            raise PermissionDenied
    form = VisaApplicationForm()
    china_form = ChinaPersonalInformationForm()
    sys_settings = SystemSetting.get_solo(company=link.company)
    countries_qs = Country.objects.filter(is_active=True)
    if link.countries.exists():
        countries_qs = countries_qs.filter(pk__in=link.countries.values("pk"))
    return render(
        request,
        "visa_app/apply.html",
        {
            "form": form,
            "china_form": china_form,
            "company": link.company,
            "countries": countries_qs,
            "categories": VisaCategory.objects.filter(is_active=True),
            "profiles": ApplicantProfile.objects.filter(is_active=True),
            "errors": [],
            "show_docs": sys_settings.show_documents_section,
            "show_china": sys_settings.show_china_section,
            "custom_form_notice": sys_settings.custom_form_notice,
            "public_link": link,
            "preview_mode": True,
        },
    )
