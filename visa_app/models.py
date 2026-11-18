from __future__ import annotations

import secrets
from typing import ClassVar

from django.conf import settings
from django.db import IntegrityError, models
from django.utils import timezone
from django.utils.text import slugify

# =========================================================
# MULTI-TENANT MODELS
# =========================================================


class Company(models.Model):
    STATUS_CHOICES: ClassVar[list[tuple[str, str]]] = [
        ("active", "Active"),
        ("suspended", "Suspended"),
        ("archived", "Archived"),
    ]

    name = models.CharField(max_length=200, unique=True)
    slug = models.SlugField(max_length=200, unique=True, blank=True)
    logo = models.ImageField(upload_to="company_logos/", null=True, blank=True)
    email = models.EmailField(blank=True)
    phone = models.CharField(max_length=30, blank=True)
    address = models.TextField(blank=True)
    is_active = models.BooleanField(
        default=True,
        help_text="Kept in sync with status. Do not edit directly.",
    )
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default="active",
        help_text="Active, Suspended, or Archived.",
    )
    suspended_at = models.DateTimeField(null=True, blank=True)
    suspension_reason = models.TextField(blank=True)
    archived_at = models.DateTimeField(null=True, blank=True)
    default_public_link = models.ForeignKey(
        "PublicFormLink",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="default_for_company",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name_plural = "Companies"

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        # Keep is_active in sync with status (single source of truth)
        self.is_active = self.status == "active"
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name


class CompanyMembership(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="membership"
    )
    company = models.ForeignKey(
        Company, on_delete=models.CASCADE, related_name="members", null=True, blank=True
    )
    role = models.CharField(max_length=20, default="staff")

    def __str__(self):
        return f"{self.user.username} - {self.role}"


# =========================================================
# REFERENCE DATA
# =========================================================


class Country(models.Model):
    REGION_CHOICES: ClassVar[list[tuple[str, str]]] = [
        ("Southeast Asia", "Southeast Asia"),
        ("East Asia", "East Asia"),
        ("Europe", "Europe"),
        ("Other Destinations", "Other Destinations"),
    ]
    name = models.CharField(max_length=120, unique=True)
    slug = models.SlugField(max_length=100, unique=True)
    iso_code = models.CharField(max_length=2, blank=True)
    region = models.CharField(
        max_length=40, choices=REGION_CHOICES, default="Other Destinations"
    )
    is_active = models.BooleanField(default=True)
    sort_order = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("sort_order", "name")

    def __str__(self):
        return self.name


class VisaCategory(models.Model):
    name = models.CharField(max_length=120, unique=True)
    slug = models.SlugField(max_length=100, unique=True)
    description = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ("name",)

    def __str__(self):
        return self.name


class ApplicantProfile(models.Model):
    name = models.CharField(max_length=120, unique=True)
    slug = models.SlugField(max_length=120, unique=True)
    description = models.TextField(blank=True)
    default_category = models.ForeignKey(
        VisaCategory,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="default_applicant_profiles",
    )
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ("name",)

    def __str__(self):
        return self.name


class VisaType(models.Model):
    country = models.ForeignKey(
        Country, on_delete=models.CASCADE, related_name="visa_types"
    )
    category = models.ForeignKey(
        VisaCategory, on_delete=models.CASCADE, related_name="visa_types"
    )
    name = models.CharField(max_length=160)
    slug = models.SlugField(max_length=120)
    description = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ("country__name", "category__name", "name")
        unique_together = ("country", "slug")

    def __str__(self):
        return f"{self.country.name} · {self.name}"


class DocumentType(models.Model):
    DOCUMENT_GROUPS: ClassVar[list[tuple[str, str]]] = [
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
    document_group = models.CharField(
        max_length=40, choices=DOCUMENT_GROUPS, default="additional"
    )
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("document_group", "name")

    def __str__(self):
        return self.name


# =========================================================
# DOCUMENT REQUIREMENTS
# =========================================================


class DocumentRequirement(models.Model):
    REQUIREMENT_TYPE_CHOICES: ClassVar[list[tuple[str, str]]] = [
        ("mandatory", "Mandatory"),
        ("optional", "Optional"),
        ("conditional", "Conditional"),
        ("not_applicable", "Not Applicable"),
    ]
    VERIFICATION_STATUS_CHOICES: ClassVar[list[tuple[str, str]]] = [
        ("draft", "Draft"),
        ("verified", "Verified"),
        ("needs_review", "Needs Review"),
        ("expired", "Expired / Outdated"),
        ("inactive", "Inactive"),
    ]
    MARITAL_CONDITIONS: ClassVar[list[tuple[str, str]]] = [
        ("", "Any"),
        ("single", "Single"),
        ("married", "Married"),
        ("divorced", "Divorced"),
        ("widowed", "Widowed"),
        ("separated", "Separated"),
    ]

    company = models.ForeignKey(
        Company,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="document_requirements",
    )
    country = models.ForeignKey(
        Country, on_delete=models.CASCADE, related_name="document_requirements"
    )
    visa_type = models.ForeignKey(
        VisaType,
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name="document_requirements",
    )
    category = models.ForeignKey(
        VisaCategory,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="document_requirements",
    )
    required_for_profiles = models.ManyToManyField(
        ApplicantProfile, related_name="required_documents", blank=True
    )
    document_type = models.ForeignKey(
        DocumentType,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="requirements",
    )
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    is_required = models.BooleanField(default=True)
    requirement_type = models.CharField(
        max_length=20, choices=REQUIREMENT_TYPE_CHOICES, default="mandatory"
    )
    conditional_instructions = models.TextField(blank=True)
    allowed_extensions = models.CharField(
        max_length=200, blank=True, default=".pdf,.jpg,.jpeg,.png"
    )
    max_file_size_kb = models.PositiveIntegerField(default=5120)
    sort_order = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)
    visible_to_client = models.BooleanField(default=True)
    verification_status = models.CharField(
        max_length=30, choices=VERIFICATION_STATUS_CHOICES, default="draft"
    )
    source_name = models.CharField(max_length=200, blank=True)
    official_source_url = models.URLField(blank=True)
    last_verified_date = models.DateField(null=True, blank=True)
    effective_date = models.DateField(null=True, blank=True)
    internal_notes = models.TextField(blank=True)
    verified_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="verified_requirements",
    )
    requires_sponsor = models.BooleanField(default=False)
    requires_children = models.BooleanField(default=False)
    requires_marital_status = models.CharField(
        max_length=20, blank=True, choices=MARITAL_CONDITIONS
    )

    class Meta:
        ordering = ("sort_order", "title")

    def __str__(self):
        return self.title


# =========================================================
# APPLICATION
# =========================================================


class Application(models.Model):
    STATUS_CHOICES: ClassVar[list[tuple[str, str]]] = [
        ("new", "New"),
        ("submitted", "Submitted"),
        ("under_review", "Under review"),
        ("needs_action", "Needs action"),
        ("approved", "Approved"),
        ("rejected", "Rejected"),
        ("archived", "Archived"),
    ]
    GENDER_CHOICES: ClassVar[list[tuple[str, str]]] = [
        ("male", "Male"),
        ("female", "Female"),
        ("other", "Other"),
    ]
    MARITAL_CHOICES: ClassVar[list[tuple[str, str]]] = [
        ("single", "Single"),
        ("married", "Married"),
        ("divorced", "Divorced"),
        ("widowed", "Widowed"),
        ("separated", "Separated"),
    ]

    company = models.ForeignKey(
        Company,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="applications",
    )
    public_link = models.ForeignKey(
        "PublicFormLink",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="applications",
    )

    application_number = models.CharField(max_length=40, unique=True)
    public_token = models.CharField(
        max_length=64, unique=True, editable=False, null=True, blank=True
    )

    profile = models.ForeignKey(
        ApplicantProfile, on_delete=models.PROTECT, related_name="applications"
    )
    category = models.ForeignKey(
        VisaCategory, on_delete=models.PROTECT, related_name="applications"
    )
    country = models.ForeignKey(
        Country, on_delete=models.PROTECT, related_name="applications"
    )
    visa_type = models.ForeignKey(
        VisaType, on_delete=models.PROTECT, related_name="applications"
    )

    full_name = models.CharField(max_length=150)
    father_name = models.CharField(max_length=200, blank=True)
    father_dob = models.DateField(null=True, blank=True)
    father_nid = models.CharField(max_length=20, blank=True)
    mother_name = models.CharField(max_length=200, blank=True)
    mother_dob = models.DateField(null=True, blank=True)
    mother_nid = models.CharField(max_length=20, blank=True)
    date_of_birth = models.DateField(null=True, blank=True)
    gender = models.CharField(max_length=20, choices=GENDER_CHOICES, blank=True)
    nationality = models.CharField(max_length=80, blank=True)
    marital_status = models.CharField(
        max_length=20, choices=MARITAL_CHOICES, blank=True
    )
    national_id_number = models.CharField(max_length=60, blank=True)

    has_children = models.BooleanField(default=False)
    number_of_children = models.PositiveIntegerField(default=0)

    passport_number = models.CharField(max_length=60)
    passport_issue_date = models.DateField(null=True, blank=True)
    passport_expiry_date = models.DateField(null=True, blank=True)
    passport_issue_place = models.CharField(max_length=150, blank=True)
    previous_passport_number = models.CharField(max_length=60, blank=True)

    email = models.EmailField(max_length=200, blank=True)
    phone = models.CharField(max_length=30)
    whatsapp_number = models.CharField(max_length=30, blank=True)
    address = models.TextField(blank=True)
    permanent_address = models.TextField(blank=True)

    occupation = models.CharField(max_length=150, blank=True)
    company_name = models.CharField(max_length=200, blank=True)
    designation = models.CharField(max_length=150, blank=True)
    employment_start_date = models.DateField(null=True, blank=True)
    monthly_income = models.DecimalField(
        max_digits=12, decimal_places=2, null=True, blank=True
    )
    office_address = models.TextField(blank=True)
    tin_number = models.CharField(max_length=60, blank=True)

    institution_name = models.CharField(max_length=200, blank=True)
    student_id = models.CharField(max_length=60, blank=True)
    course = models.CharField(max_length=200, blank=True)
    academic_year = models.CharField(max_length=50, blank=True)

    business_name = models.CharField(max_length=200, blank=True)
    business_type = models.CharField(max_length=100, blank=True)
    trade_license_number = models.CharField(max_length=100, blank=True)
    business_registration = models.CharField(max_length=100, blank=True)
    business_address = models.TextField(blank=True)

    intended_travel_date = models.DateField(null=True, blank=True)
    intended_return_date = models.DateField(null=True, blank=True)
    duration_of_stay_days = models.PositiveIntegerField(null=True, blank=True)
    number_of_travellers = models.PositiveIntegerField(default=1)
    purpose_of_travel = models.TextField(blank=True)
    previous_travel_history = models.TextField(blank=True)
    previous_visa_refusal = models.TextField(blank=True)

    is_sponsored = models.BooleanField(default=False)
    sponsor_name = models.CharField(max_length=200, blank=True)
    sponsor_relationship = models.CharField(max_length=100, blank=True)
    sponsor_occupation = models.CharField(max_length=150, blank=True)
    sponsor_phone = models.CharField(max_length=30, blank=True)
    sponsor_address = models.TextField(blank=True)

    hotel_name = models.CharField(max_length=200, blank=True)
    hotel_address = models.TextField(blank=True)
    hotel_booking_reference = models.CharField(max_length=100, blank=True)
    host_name = models.CharField(max_length=200, blank=True)
    host_contact_number = models.CharField(max_length=30, blank=True)

    emergency_contact_name = models.CharField(max_length=200, blank=True)
    emergency_contact_relationship = models.CharField(max_length=100, blank=True)
    emergency_contact_phone = models.CharField(max_length=30, blank=True)
    emergency_contact_address = models.TextField(blank=True)

    notes = models.TextField(blank=True)
    status = models.CharField(max_length=30, choices=STATUS_CHOICES, default="new")
    submitted_at = models.DateTimeField(default=timezone.now)
    checklist = models.JSONField(default=list, blank=True)
    last_updated = models.DateTimeField(auto_now=True)
    admin_notes = models.TextField(blank=True)
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
    )

    class Meta:
        ordering = ("-submitted_at", "-id")

    def __str__(self):
        return self.application_number

    @classmethod
    def generate_number(cls):
        year = timezone.localtime().strftime("%Y")
        return f"VISA-{year}-{secrets.randbelow(99999) + 1:05d}"

    def save(self, *args, **kwargs):
        if not self.public_token:
            self.public_token = secrets.token_urlsafe(32)
        if self.application_number:
            return super().save(*args, **kwargs)
        last_error = None
        for _ in range(50):
            self.application_number = self.generate_number()
            try:
                return super().save(*args, **kwargs)
            except IntegrityError as exc:
                last_error = exc
                self.application_number = ""
                continue
        raise RuntimeError(
            "Unable to assign a unique application number."
        ) from last_error

    def generate_document_checklist(self):
        qs = (
            DocumentRequirement.objects.filter(
                models.Q(company__isnull=True) | models.Q(company=self.company),
                country=self.country,
                is_active=True,
                visible_to_client=True,
            )
            .exclude(requirement_type="not_applicable")
            .filter(
                models.Q(visa_type=self.visa_type)
                | models.Q(visa_type__isnull=True)
            )
            .filter(
                models.Q(category=self.category)
                | models.Q(category__isnull=True)
            )
            .filter(
                models.Q(required_for_profiles__isnull=True)
                | models.Q(required_for_profiles=self.profile)
            )
        )

        if not self.is_sponsored:
            qs = qs.exclude(requires_sponsor=True)

        if not self.has_children:
            qs = qs.exclude(requires_children=True)

        if self.marital_status:
            qs = qs.filter(
                models.Q(requires_marital_status="")
                | models.Q(requires_marital_status=self.marital_status)
            )
        else:
            qs = qs.filter(requires_marital_status="")

        return [
            {
                "id": r.pk,
                "title": r.title,
                "description": r.description,
                "is_required": r.requirement_type == "mandatory",
                "requirement_type": r.requirement_type,
            }
            for r in qs.select_related("document_type")
            .distinct()
            .order_by("sort_order", "title")
        ]


class ApplicationDocumentRequirement(models.Model):
    STATUS_CHOICES: ClassVar[list[tuple[str, str]]] = [
        ("pending", "Pending"),
        ("uploaded", "Uploaded"),
        ("structured", "Structured form"),
        ("verified", "Verified"),
        ("rejected", "Rejected"),
        ("not_applicable", "Not Applicable"),
    ]
    application = models.ForeignKey(
        Application, on_delete=models.CASCADE, related_name="document_requirements"
    )
    source_requirement = models.ForeignKey(
        DocumentRequirement,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="application_snapshots",
    )
    document_type = models.ForeignKey(
        DocumentType,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="application_snapshots",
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
        ordering: ClassVar[list[str]] = ["sort_order", "title"]

    def __str__(self):
        return f"{self.application.application_number} · {self.title}"


class ApplicationDocument(models.Model):
    VALIDATION_STATUS_CHOICES: ClassVar[list[tuple[str, str]]] = [
        ("pending", "Pending"),
        ("valid", "Valid"),
        ("invalid", "Invalid"),
    ]
    application = models.ForeignKey(
        Application, on_delete=models.CASCADE, related_name="documents"
    )
    requirement = models.ForeignKey(
        DocumentRequirement,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="application_documents",
    )
    requirement_snapshot = models.ForeignKey(
        ApplicationDocumentRequirement,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="documents",
    )
    document_name = models.CharField(max_length=200)
    file = models.FileField(upload_to="visa_documents/%Y/%m/%d/")
    original_filename = models.CharField(max_length=255, blank=True)
    validation_status = models.CharField(
        max_length=20, choices=VALIDATION_STATUS_CHOICES, default="pending"
    )
    uploaded_at = models.DateTimeField(auto_now_add=True)
    is_verified = models.BooleanField(default=False)
    admin_note = models.TextField(blank=True)

    class Meta:
        ordering: ClassVar[list[str]] = ["uploaded_at", "document_name"]

    def __str__(self):
        return f"{self.application.application_number} · {self.document_name}"


class ApplicationNote(models.Model):
    application = models.ForeignKey(
        Application, on_delete=models.CASCADE, related_name="application_notes"
    )
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL
    )
    content = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering: ClassVar[list[str]] = ["created_at"]

    def __str__(self):
        return f"Note for {self.application.application_number}"


class ApplicationStatusHistory(models.Model):
    application = models.ForeignKey(
        Application, on_delete=models.CASCADE, related_name="status_history"
    )
    previous_status = models.CharField(max_length=30, blank=True)
    new_status = models.CharField(max_length=30)
    changed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL
    )
    changed_at = models.DateTimeField(auto_now_add=True)
    note = models.TextField(blank=True)

    class Meta:
        ordering: ClassVar[list[str]] = ["-changed_at"]

    def __str__(self):
        return f"{self.application.application_number} · {self.previous_status} → {self.new_status}"


# =========================================================
# CHINA-SPECIFIC
# =========================================================


class ChinaPersonalInformation(models.Model):
    application = models.OneToOneField(
        Application, on_delete=models.CASCADE, related_name="china_personal_info"
    )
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
    LEVEL_CHOICES: ClassVar[list[tuple[str, str]]] = [
        ("high_school", "High School"),
        ("college", "College"),
        ("last_education", "Last Education"),
    ]
    china_info = models.ForeignKey(
        ChinaPersonalInformation,
        on_delete=models.CASCADE,
        related_name="education_records",
    )
    level = models.CharField(max_length=30, choices=LEVEL_CHOICES)
    years_from = models.PositiveIntegerField(null=True, blank=True)
    years_to = models.PositiveIntegerField(null=True, blank=True)
    institution_name = models.CharField(max_length=200, blank=True)
    major = models.CharField(max_length=200, blank=True)
    sort_order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering: ClassVar[list[str]] = ["level", "sort_order"]

    def __str__(self):
        level_display = dict(self.LEVEL_CHOICES).get(self.level, self.level)
        return f"{level_display} · {self.institution_name or '—'}"


class FamilyMember(models.Model):
    RELATION_CHOICES: ClassVar[list[tuple[str, str]]] = [
        ("father", "Father"),
        ("mother", "Mother"),
        ("spouse", "Spouse"),
        ("child", "Child"),
    ]
    china_info = models.ForeignKey(
        ChinaPersonalInformation,
        on_delete=models.CASCADE,
        related_name="family_members",
    )
    relation = models.CharField(max_length=20, choices=RELATION_CHOICES)
    name = models.CharField(max_length=200, blank=True)
    nationality = models.CharField(max_length=80, blank=True)
    date_of_birth = models.DateField(null=True, blank=True)
    is_applicable = models.BooleanField(default=True)
    sort_order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering: ClassVar[list[str]] = ["relation", "sort_order"]

    def __str__(self):
        relation_display = dict(self.RELATION_CHOICES).get(self.relation, self.relation)
        return f"{relation_display} · {self.name or '—'}"


# =========================================================
# SYSTEM SETTINGS
# =========================================================


class SystemSetting(models.Model):
    company = models.OneToOneField(
        Company,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="settings",
    )

    show_documents_section = models.BooleanField(
        default=True,
        help_text="If unchecked, the entire Documents step will be hidden from the public application form.",
    )
    show_china_section = models.BooleanField(
        default=True,
        help_text="If unchecked, the China additional info step will be hidden even when China is selected.",
    )
    custom_form_notice = models.TextField(
        blank=True,
        help_text="Optional custom HTML/text shown at the top of the application form. Leave blank to hide.",
    )
    custom_confirmation_notice = models.TextField(
        blank=True,
        help_text="Optional custom HTML/text shown on the submission confirmation page. Leave blank to hide.",
    )

    class Meta:
        verbose_name = "System Setting"
        verbose_name_plural = "System Settings"

    def __str__(self):
        return (
            f"Settings for {self.company.name}"
            if self.company
            else "Global System Settings"
        )

    @classmethod
    def get_solo(cls, company=None):
        obj = cls.objects.filter(company=company).first()
        if not obj:
            obj = cls.objects.create(company=company)
        return obj


# =========================================================
# AUDIT LOG (Stage 3)
# =========================================================


class AuditLog(models.Model):
    """
    Immutable record of important actions. Never deleted or edited by staff.
    Uses SET_NULL so logs survive company/user deletions.
    """

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="audit_logs",
    )
    company = models.ForeignKey(
        Company,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="audit_logs",
    )
    action = models.CharField(max_length=100, db_index=True)
    target_model = models.CharField(max_length=100, blank=True)
    target_id = models.CharField(max_length=100, blank=True)
    metadata = models.JSONField(default=dict, blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(
                fields=["company", "-created_at"], name="auditlog_company_time_idx"
            ),
            models.Index(
                fields=["action", "-created_at"], name="auditlog_action_time_idx"
            ),
        ]

    def __str__(self):
        return f"{self.action} · {self.target_model}#{self.target_id} · {self.created_at:%Y-%m-%d %H:%M}"


# =========================================================
# PUBLIC FORM LINK (Stage 4)
# =========================================================


class PublicFormLink(models.Model):
    """
    Agency-issued public application link with secure token.
    Clients open /f/<token>/ to fill the form for a specific company.
    Never accept agency ID from client — resolve from token.
    """

    company = models.ForeignKey(
        Company,
        on_delete=models.CASCADE,
        related_name="public_links",
    )
    token = models.CharField(max_length=40, unique=True, db_index=True)
    title = models.CharField(max_length=100)
    is_active = models.BooleanField(default=True)
    expires_at = models.DateTimeField(null=True, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="created_public_links",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    submission_count = models.PositiveIntegerField(default=0)

    # Optional restrictions — empty means "all allowed"
    countries = models.ManyToManyField(
        Country,
        blank=True,
        related_name="allowed_in_links",
    )
    categories = models.ManyToManyField(
        VisaCategory,
        blank=True,
        related_name="allowed_in_links",
    )

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.title} · {self.company.name}"

    @staticmethod
    def generate_token():
        return secrets.token_urlsafe(24)

    def is_valid(self):
        """True if the link can currently accept submissions."""
        if not self.is_active:
            return False
        if not self.company.is_active:
            return False
        if self.expires_at and timezone.now() > self.expires_at:
            return False
        return True

    def allows_country(self, country):
        if not self.countries.exists():
            return True
        return self.countries.filter(pk=country.pk).exists()

    def allows_category(self, category):
        if not self.categories.exists():
            return True
        return self.categories.filter(pk=category.pk).exists()

    def save(self, *args, **kwargs):
        if not self.token:
            self.token = self.generate_token()
        super().save(*args, **kwargs)
