"""
Country-aware and profile-aware document requirement seed.

Layers (highest priority last):
  1. BASE_DOCS           — every applicant, every country
  2. PROFILE_DOCS        — student / business-owner / employee specific
  3. COUNTRY_DOCS        — country-wide additions
  4. COUNTRY_PROFILE_DOCS — country × profile combinations

Usage:
    python3 manage.py seed_all --clear --optional   # wipe + permissive
    python3 manage.py seed_all --clear              # wipe + realistic
    python3 manage.py seed_all --dry-run            # preview only
"""
from django.core.management.base import BaseCommand
from django.db import transaction
from visa_app.models import (
    ApplicantProfile, Country, VisaCategory, DocumentType,
    VisaType, Company, SystemSetting, DocumentRequirement,
)

LEVELS = {"mandatory": 3, "conditional": 2, "optional": 1, "not_applicable": 0}

PROFILES = [
    ("student", "Student"),
    ("business-owner", "Business Owner"),
    ("employee", "Employee"),
]

COUNTRIES = [
    ("china", "China", "CN", "East Asia"),
    ("india", "India", "IN", "Other Destinations"),
    ("japan", "Japan", "JP", "East Asia"),
    ("south-korea", "South Korea", "KR", "East Asia"),
    ("malaysia", "Malaysia", "MY", "Southeast Asia"),
    ("singapore", "Singapore", "SG", "Southeast Asia"),
    ("thailand", "Thailand", "TH", "Southeast Asia"),
    ("turkey", "Turkey", "TR", "Other Destinations"),
    ("uae", "United Arab Emirates", "AE", "Other Destinations"),
]

CATEGORIES = [
    ("tourist-visitor", "Tourist / Visitor"),
    ("student-study", "Student / Study"),
    ("business", "Business"),
    ("work", "Work"),
    ("family-visit", "Family Visit"),
    ("medical", "Medical"),
]

# IMPORTANT: only valid document_group values
# (identity, financial, business, employment, education, travel, additional)
DOC_TYPES = [
    ("original-passport", "Passport Copy", "identity"),
    ("passport-photograph", "Recent Passport-size Photograph", "identity"),
    ("national-id-copy", "National ID Card Copy", "identity"),
    ("admission-letter", "Admission / Offer Letter", "education"),
    ("academic-certificates", "Academic Transcripts & Certificates", "education"),
    ("student-id-card", "Student ID Card", "education"),
    ("ielts-toefl-certificate", "IELTS / TOEFL Report", "education"),
    ("study-plan", "Statement of Purpose (SOP)", "education"),
    ("coe", "JW202 / JW201 Form", "education"),
    ("trade-license", "Trade License", "business"),
    ("company-letterhead", "Company Letterhead", "business"),
    ("income-tax-return", "Income Tax Return", "financial"),
    ("employment-certificate", "Employment Certificate", "employment"),
    ("salary-certificate", "Salary Certificate", "employment"),
    ("noc-letter", "NOC / Leave Approval", "employment"),
    ("personal-bank-statement", "Bank Statement", "financial"),
    ("travel-insurance", "Travel Insurance", "travel"),
    ("itinerary", "Flight Itinerary", "travel"),
    ("hotel-reservation", "Hotel Booking", "travel"),
    ("medical-certificate", "Medical Examination Report", "additional"),
    ("sponsor-undertaking", "Sponsor Undertaking", "financial"),
]

# Layer 1 — all profiles, all countries
BASE_DOCS = [
    ("original-passport", "Passport Copy", 10, "mandatory"),
    ("passport-photograph", "Recent Passport-size Photograph", 20, "mandatory"),
    ("national-id-copy", "National ID Card Copy", 30, "optional"),
]

# Layer 2 — profile-specific
PROFILE_DOCS = {
    "student": [
        ("admission-letter", "Admission / Offer Letter", 40, "mandatory"),
        ("academic-certificates", "Academic Transcripts", 50, "mandatory"),
        ("student-id-card", "Student ID Card", 60, "optional"),
        ("ielts-toefl-certificate", "IELTS / TOEFL Report", 70, "optional"),
        ("study-plan", "Statement of Purpose (SOP)", 80, "optional"),
        ("personal-bank-statement", "Bank Statement / Proof of Funds", 90, "mandatory"),
    ],
    "business-owner": [
        ("trade-license", "Trade License", 40, "mandatory"),
        ("income-tax-return", "Income Tax Return", 50, "optional"),
        ("company-letterhead", "Company Letterhead", 60, "optional"),
        ("personal-bank-statement", "Personal Bank Statement", 70, "mandatory"),
    ],
    "employee": [
        ("employment-certificate", "Employment Certificate", 40, "mandatory"),
        ("salary-certificate", "Salary Certificate", 50, "optional"),
        ("noc-letter", "NOC / Leave Approval", 60, "optional"),
        ("personal-bank-statement", "Personal Bank Statement", 70, "mandatory"),
    ],
}

# Layer 3 — country-wide extras
COUNTRY_DOCS = {
    "china": [
        ("travel-insurance", "Travel Insurance (China)", 100, "mandatory"),
        ("medical-certificate", "Medical Examination Report", 110, "optional"),
    ],
    "japan": [
        ("travel-insurance", "Travel Insurance (Japan)", 100, "mandatory"),
        ("sponsor-undertaking", "Financial Guarantee Letter", 110, "optional"),
    ],
    "south-korea": [
        ("travel-insurance", "Travel Insurance (Korea)", 100, "mandatory"),
    ],
    "uae": [
        ("personal-bank-statement", "Bank Statement (6 months)", 100, "mandatory"),
        ("travel-insurance", "Travel Insurance (UAE)", 110, "mandatory"),
    ],
    "turkey": [
        ("travel-insurance", "Travel Insurance (Turkey)", 100, "mandatory"),
    ],
    "india": [
        ("personal-bank-statement", "Bank Statement (6 months)", 100, "mandatory"),
    ],
    "malaysia": [
        ("itinerary", "Flight Itinerary", 100, "mandatory"),
        ("hotel-reservation", "Hotel Booking", 110, "optional"),
    ],
    "singapore": [
        ("itinerary", "Flight Itinerary", 100, "mandatory"),
    ],
    "thailand": [
        ("itinerary", "Flight Itinerary", 100, "optional"),
    ],
}

# Layer 4 — country + profile combos
COUNTRY_PROFILE_DOCS = {
    "china": {
        "student": [("coe", "JW202 / JW201 Form", 120, "mandatory")],
    },
    "malaysia": {
        "student": [("admission-letter", "EMGS Approval Letter", 120, "mandatory")],
    },
    "singapore": {
        "student": [("admission-letter", "Student Pass (Form 14A)", 120, "mandatory")],
    },
}


class Command(BaseCommand):
    help = "Seed country-aware and profile-aware demo data (idempotent)."

    def add_arguments(self, parser):
        parser.add_argument("--company-slug", default="default-agency")
        parser.add_argument("--optional", action="store_true",
                            help="Force all requirements to 'optional'.")
        parser.add_argument("--clear", action="store_true",
                            help="Delete existing requirements first.")
        parser.add_argument("--dry-run", action="store_true")

    @transaction.atomic
    def handle(self, *args, **opts):
        req_type_override = "optional" if opts["optional"] else None
        company_slug = opts["company_slug"]
        dry_run = opts["dry_run"]

        # --- Reference data ---
        for slug, name in PROFILES:
            ApplicantProfile.objects.update_or_create(
                slug=slug, defaults={"name": name, "is_active": True})
        ApplicantProfile.objects.exclude(
            slug__in=[s for s, _ in PROFILES]).update(is_active=False)

        for order, (slug, name, iso, region) in enumerate(COUNTRIES):
            Country.objects.update_or_create(
                slug=slug, defaults={
                    "name": name, "iso_code": iso, "region": region,
                    "is_active": True, "sort_order": order})

        for slug, name in CATEGORIES:
            VisaCategory.objects.update_or_create(
                slug=slug, defaults={"name": name, "is_active": True})

        for slug, name, group in DOC_TYPES:
            DocumentType.objects.update_or_create(
                slug=slug, defaults={
                    "name": name, "document_group": group, "is_active": True})

        for country in Country.objects.filter(is_active=True):
            for cat_slug, _ in CATEGORIES:
                cat = VisaCategory.objects.get(slug=cat_slug)
                VisaType.objects.update_or_create(
                    country=country, category=cat,
                    slug=f"{country.slug}-{cat.slug}",
                    defaults={
                        "name": f"{country.name} {cat.name} Visa",
                        "is_active": True})

        company, _ = Company.objects.update_or_create(
            slug=company_slug,
            defaults={"name": "Default Agency", "email": "agency@example.com",
                      "phone": "01700000000", "address": "", "is_active": True})
        setting = SystemSetting.get_solo(company=company)
        setting.show_documents_section = True
        setting.show_china_section = True
        setting.save()

        # --- Aggregate ---
        aggregated = {}

        def add(country_slug, dt_slug, title, req_type, order, profile_slug=None):
            key = (country_slug, dt_slug)
            if key not in aggregated:
                aggregated[key] = {
                    "title": title,
                    "req_type": req_type,
                    "profiles": set() if profile_slug is None else {profile_slug},
                    "order": order,
                }
                return
            entry = aggregated[key]
            if LEVELS[req_type] >= LEVELS[entry["req_type"]]:
                entry["req_type"] = req_type
                entry["title"] = title
                entry["order"] = min(entry["order"], order)
            if profile_slug is None:
                entry["profiles"] = set()
            elif entry["profiles"]:
                entry["profiles"].add(profile_slug)

        active = list(Country.objects.filter(is_active=True))

        for c in active:
            for dt, title, order, rtype in BASE_DOCS:
                add(c.slug, dt, title, rtype, order)

        for profile_slug, docs in PROFILE_DOCS.items():
            for c in active:
                for dt, title, order, rtype in docs:
                    add(c.slug, dt, title, rtype, order, profile_slug=profile_slug)

        for c in active:
            for dt, title, order, rtype in COUNTRY_DOCS.get(c.slug, []):
                add(c.slug, dt, title, rtype, order)

        for c in active:
            for profile_slug, docs in COUNTRY_PROFILE_DOCS.get(c.slug, {}).items():
                for dt, title, order, rtype in docs:
                    add(c.slug, dt, title, rtype, order, profile_slug=profile_slug)

        # --- Preview or apply ---
        if dry_run:
            self.stdout.write(f"Would create {len(aggregated)} unique reqs:\n")
            for (cs, dt), spec in sorted(aggregated.items()):
                profs = ", ".join(sorted(spec["profiles"])) or "ALL"
                self.stdout.write(f"  {cs:15} | {dt:28} | {spec['req_type']:10} | {profs}")
            return

        if opts["clear"]:
            n = DocumentRequirement.objects.filter(company=company).delete()[0]
            self.stdout.write(self.style.WARNING(f"Cleared {n} existing requirements"))

        created = updated = 0
        for (cs, dt_slug), spec in aggregated.items():
            country = Country.objects.get(slug=cs)
            dt = DocumentType.objects.get(slug=dt_slug)
            req_type = req_type_override or spec["req_type"]

            req, is_new = DocumentRequirement.objects.update_or_create(
                company=company, country=country,
                category=None, visa_type=None, document_type=dt,
                defaults={
                    "title": spec["title"],
                    "requirement_type": req_type,
                    "sort_order": spec["order"],
                    "is_active": True,
                    "visible_to_client": True,
                    "allowed_extensions": ".pdf,.jpg,.jpeg,.png",
                    "max_file_size_kb": 5120,
                })
            if spec["profiles"]:
                req.required_for_profiles.set(
                    ApplicantProfile.objects.filter(slug__in=spec["profiles"]))
            else:
                req.required_for_profiles.clear()
            created += int(is_new)
            updated += int(not is_new)

        total = DocumentRequirement.objects.filter(company=company).count()
        self.stdout.write(self.style.SUCCESS(
            f"\nCompany: {company.slug}"
            f"\nRequirements: {total} (created {created}, updated {updated})"
        ))

        # Matrix
        from visa_app.views import _get_requirements, _resolve_category_and_visa_type
        columns = ["china", "india", "uae", "japan", "thailand", "singapore", "malaysia"]
        self.stdout.write("\n" + "=" * 70)
        self.stdout.write("Matrix: doc count per (profile × country)")
        self.stdout.write("=" * 70)
        header = f"  {'PROFILE':16} | " + " | ".join(f"{c:9}" for c in columns)
        self.stdout.write(header)
        self.stdout.write("  " + "-" * (len(header) - 2))
        for profile_slug in ["student", "business-owner", "employee"]:
            profile = ApplicantProfile.objects.get(slug=profile_slug)
            row = [f"  {profile_slug:16} |"]
            for cs in columns:
                country = Country.objects.get(slug=cs)
                cat, vt = _resolve_category_and_visa_type(profile, country)
                n = _get_requirements(country, cat, vt, profile, company).count()
                row.append(f" {n:^9} |")
            self.stdout.write("".join(row))

        self.stdout.write("\nSample — student + china:")
        profile = ApplicantProfile.objects.get(slug="student")
        country = Country.objects.get(slug="china")
        cat, vt = _resolve_category_and_visa_type(profile, country)
        for r in _get_requirements(country, cat, vt, profile, company):
            self.stdout.write(f"  • {r.title:48} [{r.requirement_type}]")
