from django.db.models import Q
from visa_app.models import Country, DocumentRequirement

print("\n===== COUNTRIES IN DATABASE =====")
for c in Country.objects.all().order_by("name"):
    print(c.id, c.name, c.slug, "ACTIVE:", c.is_active)

print("\n===== CHECKLIST REQUIREMENTS =====")
slugs = [
    "original-passport", "passport-photograph",
    "trade-license", "company-letterhead", "visiting-card",
    "personal-bank-statement", "bank-solvency-certificate",
    "student-id-card", "noc-letter", "salary-certificate",
    "tin-certificate", "income-tax-return", "national-id-copy",
    "confirmed-air-ticket",
]

qs = DocumentRequirement.objects.select_related(
    "company", "country", "document_type"
).filter(
    Q(document_type__slug__in=slugs)
    | Q(title__icontains="personal information")
).order_by("country__name", "company__slug", "sort_order")

for r in qs:
    profiles = list(r.required_for_profiles.values_list("slug", flat=True))
    print(
        "ID:", r.id,
        "| Country:", r.country.name,
        "| Agency:", r.company.slug if r.company else "GLOBAL",
        "| Document:", r.document_type.slug if r.document_type else "CUSTOM",
        "| Title:", r.title,
        "| Profiles:", profiles or "ALL",
        "| Type:", r.requirement_type,
        "| Active:", r.is_active,
        "| Visible:", r.visible_to_client
    )
