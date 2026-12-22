from typing import ClassVar

from django.contrib import admin
from django.utils import timezone

from .models import (
    ApplicantProfile,
    Application,
    ApplicationDocument,
    ApplicationDocumentRequirement,
    ApplicationNote,
    ApplicationStatusHistory,
    AuditLog,
    ChinaPersonalInformation,
    Company,
    CompanyMembership,
    Country,
    DocumentRequirement,
    DocumentType,
    EducationRecord,
    FamilyMember,
    SystemSetting,
    VisaCategory,
    VisaType,
)

# =========================================================
# MULTI-TENANT ADMIN REGISTRATIONS
# =========================================================


@admin.register(Company)
class CompanyAdmin(admin.ModelAdmin):
    list_display: ClassVar[list[str]] = [
        "name",
        "slug",
        "status",
        "is_active",
        "email",
        "created_at",
    ]
    list_filter: ClassVar[list[str]] = ["status", "is_active"]
    search_fields: ClassVar[list[str]] = ["name", "slug", "email"]
    prepopulated_fields: ClassVar[dict[str, tuple[str, ...]]] = {"slug": ("name",)}
    readonly_fields: ClassVar[list[str]] = [
        "is_active",
        "suspended_at",
        "archived_at",
        "created_at",
    ]
    actions: ClassVar[list[str]] = [
        "activate_selected",
        "suspend_selected",
        "archive_selected",
    ]

    @admin.action(description="Activate selected companies")
    def activate_selected(self, request, queryset):
        for company in queryset:
            company.status = "active"
            company.suspended_at = None
            company.suspension_reason = ""
            company.save()
        self.message_user(request, f"{queryset.count()} company(ies) activated.")

    @admin.action(description="Suspend selected companies")
    def suspend_selected(self, request, queryset):
        for company in queryset:
            company.status = "suspended"
            company.suspended_at = timezone.now()
            company.save()
        self.message_user(request, f"{queryset.count()} company(ies) suspended.")

    @admin.action(description="Archive selected companies")
    def archive_selected(self, request, queryset):
        for company in queryset:
            company.status = "archived"
            company.archived_at = timezone.now()
            company.save()
        self.message_user(request, f"{queryset.count()} company(ies) archived.")


@admin.register(CompanyMembership)
class CompanyMembershipAdmin(admin.ModelAdmin):
    list_display: ClassVar[list[str]] = ["user", "company", "role"]
    list_filter: ClassVar[list[str]] = ["role", "company"]
    search_fields: ClassVar[list[str]] = ["user__username", "company__name"]


# =========================================================
# EXISTING ADMIN REGISTRATIONS (unchanged)
# =========================================================


@admin.register(SystemSetting)
class SystemSettingAdmin(admin.ModelAdmin):
    def has_add_permission(self, _request):
        return not SystemSetting.objects.exists()


@admin.register(Country)
class CountryAdmin(admin.ModelAdmin):
    list_display: ClassVar[list[str]] = [
        "name",
        "iso_code",
        "region",
        "is_active",
        "sort_order",
    ]
    list_filter: ClassVar[list[str]] = ["region", "is_active"]
    search_fields: ClassVar[list[str]] = ["name", "iso_code"]


@admin.register(VisaCategory)
class VisaCategoryAdmin(admin.ModelAdmin):
    list_display: ClassVar[list[str]] = ["name", "is_active"]
    list_filter: ClassVar[list[str]] = ["is_active"]
    search_fields: ClassVar[list[str]] = ["name"]


@admin.register(ApplicantProfile)
class ApplicantProfileAdmin(admin.ModelAdmin):
    list_display: ClassVar[list[str]] = [
        "name", "slug", "default_category", "is_active"
    ]
    list_filter: ClassVar[list[str]] = ["is_active", "default_category"]
    search_fields: ClassVar[list[str]] = ["name", "slug"]
    autocomplete_fields = ["default_category"]


@admin.register(VisaType)
class VisaTypeAdmin(admin.ModelAdmin):
    list_display: ClassVar[list[str]] = ["country", "category", "name", "is_active"]
    list_filter: ClassVar[list[str]] = ["country", "category", "is_active"]
    search_fields: ClassVar[list[str]] = ["name", "country__name"]


@admin.register(DocumentType)
class DocumentTypeAdmin(admin.ModelAdmin):
    list_display: ClassVar[list[str]] = ["name", "document_group", "is_active"]
    list_filter: ClassVar[list[str]] = ["document_group", "is_active"]
    search_fields: ClassVar[list[str]] = ["name", "slug"]


@admin.register(DocumentRequirement)
class DocumentRequirementAdmin(admin.ModelAdmin):
    list_display: ClassVar[list[str]] = [
        "title",
        "company",
        "country",
        "visa_type",
        "category",
        "document_type",
        "requirement_type",
        "visible_to_client",
        "requires_sponsor",
        "requires_children",
        "requires_marital_status",
        "verification_status",
        "is_active",
    ]
    list_filter: ClassVar[list[str]] = [
        "company",
        "country",
        "category",
        "requirement_type",
        "verification_status",
        "visible_to_client",
        "requires_sponsor",
        "requires_children",
        "is_active",
    ]
    search_fields: ClassVar[list[str]] = ["title", "country__name"]
    filter_horizontal: ClassVar[list[str]] = ["required_for_profiles"]
    autocomplete_fields: ClassVar[list[str]] = ["document_type"]


class ApplicationDocumentInline(admin.TabularInline):
    model = ApplicationDocument
    extra = 0
    fields: ClassVar[list[str]] = ["document_name", "file", "is_verified", "admin_note"]
    readonly_fields: ClassVar[list[str]] = ["uploaded_at"]


@admin.register(Application)
class ApplicationAdmin(admin.ModelAdmin):
    list_display: ClassVar[list[str]] = [
        "application_number",
        "company",
        "full_name",
        "country",
        "visa_type",
        "marital_status",
        "has_children",
        "is_sponsored",
        "status",
        "submitted_at",
    ]
    list_filter: ClassVar[list[str]] = [
        "company",
        "status",
        "country",
        "category",
        "profile",
        "marital_status",
        "has_children",
        "is_sponsored",
    ]
    search_fields: ClassVar[list[str]] = [
        "application_number",
        "full_name",
        "phone",
        "passport_number",
        "email",
    ]
    readonly_fields: ClassVar[list[str]] = [
        "application_number",
        "submitted_at",
        "last_updated",
    ]
    inlines: ClassVar[list[type[admin.TabularInline]]] = [ApplicationDocumentInline]


@admin.register(ApplicationDocument)
class ApplicationDocumentAdmin(admin.ModelAdmin):
    list_display: ClassVar[list[str]] = [
        "application",
        "document_name",
        "original_filename",
        "is_verified",
        "uploaded_at",
    ]
    list_filter: ClassVar[list[str]] = ["is_verified"]
    search_fields: ClassVar[list[str]] = [
        "document_name",
        "application__application_number",
    ]


@admin.register(ApplicationDocumentRequirement)
class SnapshotAdmin(admin.ModelAdmin):
    list_display: ClassVar[list[str]] = [
        "application",
        "title",
        "is_required",
        "is_conditional",
        "status",
    ]
    list_filter: ClassVar[list[str]] = ["status", "is_required", "is_conditional"]


@admin.register(ApplicationNote)
class ApplicationNoteAdmin(admin.ModelAdmin):
    list_display: ClassVar[list[str]] = ["application", "author", "created_at"]


@admin.register(ApplicationStatusHistory)
class StatusHistoryAdmin(admin.ModelAdmin):
    list_display: ClassVar[list[str]] = [
        "application",
        "previous_status",
        "new_status",
        "changed_by",
        "changed_at",
    ]
    readonly_fields: ClassVar[list[str]] = [
        "previous_status",
        "new_status",
        "changed_by",
        "changed_at",
    ]


class EduInline(admin.TabularInline):
    model = EducationRecord
    extra = 0


class FamInline(admin.TabularInline):
    model = FamilyMember
    extra = 0
    fields: ClassVar[list[str]] = [
        "relation",
        "name",
        "nationality",
        "date_of_birth",
        "is_applicable",
        "sort_order",
    ]


@admin.register(ChinaPersonalInformation)
class ChinaAdmin(admin.ModelAdmin):
    list_display: ClassVar[list[str]] = [
        "application",
        "employer_name",
        "city_to_stay",
        "arrival_date",
    ]
    search_fields: ClassVar[list[str]] = [
        "application__application_number",
        "employer_name",
    ]
    inlines: ClassVar[list[type[admin.TabularInline]]] = [EduInline, FamInline]


@admin.register(FamilyMember)
class FamilyMemberAdmin(admin.ModelAdmin):
    list_display: ClassVar[list[str]] = [
        "china_info",
        "relation",
        "name",
        "nationality",
        "is_applicable",
        "sort_order",
    ]
    list_filter: ClassVar[list[str]] = ["relation", "is_applicable"]
    search_fields: ClassVar[list[str]] = ["name"]


admin.site.register(EducationRecord)


# =========================================================
# AUDIT LOG (Stage 3) — strictly read-only
# =========================================================


@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    list_display: ClassVar[list[str]] = [
        "created_at",
        "action",
        "user",
        "company",
        "target_model",
        "target_id",
        "ip_address",
    ]
    list_filter: ClassVar[list[str]] = [
        "action",
        "company",
        "target_model",
    ]
    search_fields: ClassVar[list[str]] = [
        "action",
        "target_id",
        "target_model",
        "user__username",
    ]
    date_hierarchy: ClassVar[str] = "created_at"
    readonly_fields: ClassVar[list[str]] = [
        "user",
        "company",
        "action",
        "target_model",
        "target_id",
        "metadata",
        "ip_address",
        "user_agent",
        "created_at",
    ]
    fieldsets: ClassVar[tuple] = (
        ("Who", {"fields": ("user", "ip_address", "user_agent")}),
        ("What", {"fields": ("action", "target_model", "target_id", "company")}),
        ("Details", {"fields": ("metadata",)}),
        ("When", {"fields": ("created_at",)}),
    )

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def has_view_permission(self, request, obj=None):
        return request.user.is_superuser
