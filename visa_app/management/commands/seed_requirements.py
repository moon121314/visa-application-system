"""
Country-aware and profile-aware document requirement seeding.

Layers:
  1. BASE_DOCS              → every applicant, every country
  2. PROFILE_DOCS           → student / business-owner / employee specific
  3. COUNTRY_EXTRAS         → country-specific additional documents
  4. COUNTRY_PROFILE_EXTRAS → country × profile combinations

Example result:
  student + china   → base + student docs + China extras + JW202
  employee + india  → base + employee docs + India bank statement
  business + uae    → base + business docs + UAE bank + UAE insurance

Usage:
    python3 manage.py seed_requirements --clear
    python3 manage.py seed_requirements --clear --optional
    python3 manage.py seed_requirements --dry-run
"""
from django.core.management.base import BaseCommand
from django.db import transaction

from visa_app.models import (
    ApplicantProfile, Country, DocumentType, Company,
    DocumentRequirement,
)


# ------------------------------------------------------------------
# Layer 1 — documents every applicant needs, regardless of profile
# ------------------------------------------------------------------
BASE_DOCS = [
    # (doc_type_slug, title, requirement_type, sort_order)
    ("original-passport",    "Valid Passport (6+ months, 2 blank pages)", "mandatory", 10),
    ("passport-photograph",  "Recent Passport-size Photograph",           "mandatory", 20),
    ("national-id-copy",     "National ID Card Copy",                     "optional",  30),
]

# ------------------------------------------------------------------
# Layer 2 — profile-specific documents
# ------------------------------------------------------------------
PROFILE_DOCS = {
    "student": [
        ("admission-letter",       "University Admission / Offer Letter",     "mandatory", 40),
        ("academic-certificates",  "Academic Transcripts & Certificates",     "mandatory", 50),
        ("student-id-card",        "Current Student ID",                      "optional",  60),
        ("ielts-toefl-certificate","IELTS / TOEFL Test Report",               "optional",  70),
        ("study-plan",             "Statement of Purpose (SOP)",              "optional",  80),
    ],
    "business-owner": [
        ("trade-license",          "Trade License (updated)",                 "mandatory", 40),
        ("income-tax-return",      "Income Tax Return / TIN",                 "optional",  50),
        ("company-letterhead",     "Company Letterhead",                      "optional",  60),
        ("personal-bank-statement","Personal Bank Statement (6 months)",      "mandatory", 70),
    ],
    "employee": [
        ("employment-certificate", "Employment Certificate",                  "mandatory", 40),
        ("salary-certificate",     "Salary Certificate",                      "optional",  50),
        ("noc-letter",             "No Objection Certificate (NOC)",          "optional",  60),
        ("personal-bank-statement","Personal Bank Statement (6 months)",      "mandatory", 70),
    ],
}

# ------------------------------------------------------------------
# Layer 3 — country-specific extras (apply to all profiles in that country)
# ------------------------------------------------------------------
COUNTRY_EXTRAS = {
    "china": [
        ("travel-insurance",       "Travel Insurance (China requirement)",    "mandatory", 100),
        ("medical-certificate",    "Medical Examination Report",              "optional",  110),
    ],
    "japan": [
        ("travel-insurance",       "Travel Insurance (Japan requirement)",    "mandatory", 100),
        ("sponsor-undertaking",    "Financial Guarantee Letter",              "optional",  110),
    ],
    "south-korea": [
        ("travel-insurance",       "Travel Insurance (Korea requirement)",    "mandatory", 100),
    ],
    "uae": [
        ("personal-bank-statement","Bank Statement (UAE requirement)",        "mandatory", 100),
        ("travel-insurance",       "Travel Insurance (UAE requirement)",      "mandatory", 110),
    ],
    "turkey": [
        ("travel-insurance",       "Travel Insurance (Turkey requirement)",   "mandatory", 100),
    ],
    "india": [
        ("personal-bank-statement","Bank Statement (6 months)",               "mandatory", 100),
    ],
    "malaysia": [
        ("itinerary",              "Flight Itinerary (Malaysia requirement)", "mandatory", 100),
    ],
    "singapore": [
        ("itinerary",              "Flight Itinerary (Singapore requirement)","mandatory", 100),
    ],
    "thailand": [
        ("itinerary",              "Flight Itinerary (optional)",             "optional",  100),
    ],
}

# ------------------------------------------------------------------
# Layer 4 — country × profile specific extras
# ------------------------------------------------------------------
COUNTRY_PROFILE_EXTRAS = {
    "china": {
        "student": [
            ("coe", "JW202 / JW201 Visa Application Form", "mandatory", 120),
        ],
    },
    "malaysia": {
        "student": [
            ("admission-letter", "EMGS Approval Letter", "mandatory", 120),
        ],
    },
    "singapore": {
        "student": [
            ("admission-letter", "Student Pass Approval (Form 14A)", "mandatory", 120),
        ],
    },
}

LEVELS = {"mandatory": 3, "conditional": 2, "optional": 1, "not_applicable": 0}


class Command(BaseCommand):
    help = "Seed country-aware and profile-aware document requirements."

    def add_arguments(self, parser):
        parser.add_argument("--company-slug", default="default-agency")
        parser.add_argument("--clear", action="store_true",
                            help="Delete existing requirements first.")
        parser.add_argument("--dry-run", action="store_true",
                            help="Preview only, don't write.")
        parser.add_argument("--optional", action="store_true",
                            help="Force every requirement to 'optional'.")

    @transaction.atomic
    def handle(self, *args, **opts):
        try:
            company = Company.objects.get(slug=opts["company_slug"])
        except Company.DoesNotExist:
            self.stderr.write(self.style.ERROR(
                f"Company '{opts['company_slug']}' not found. Run seed_all first."
            ))
            return

        aggregated = self._aggregate()

        if opts["clear"] and not opts["dry_run"]:
            n = DocumentRequirement.objects.filter(company=company).delete()[0]
            self.stdout.write(self.style.WARNING(f"Cleared {n} existing requirements"))

        created = updated = 0
        for (country_slug, dt_slug), spec in sorted(aggregated.items()):
            country = Country.objects.get(slug=country_slug)
            dt = DocumentType.objects.get(slug=dt_slug)
            req_type = "optional" if opts["optional"] else spec["type"]

            if opts["dry_run"]:
                prof = ", ".join(sorted(spec["profiles"])) or "ALL"
                self.stdout.write(
                    f"  {country_slug:15} | {dt_slug:25} | {req_type:10} | profiles=[{prof}]"
                )
                continue

            req, is_new = DocumentRequirement.objects.update_or_create(
                company=company, country=country,
                category=None, visa_type=None, document_type=dt,
                defaults={
                    "title": spec["title"],
                    "requirement_type": req_type,
                    "is_active": True,
                    "visible_to_client": True,
                    "allowed_extensions": ".pdf,.jpg,.jpeg,.png",
                    "max_file_size_kb": 5120,
                    "sort_order": spec["sort_order"],
                },
            )

            if spec["profiles"]:
                req.required_for_profiles.set(
                    ApplicantProfile.objects.filter(slug__in=spec["profiles"])
                )
            else:
                req.required_for_profiles.clear()

            created += int(is_new)
            updated += int(not is_new)

        if opts["dry_run"]:
            self.stdout.write(self.style.SUCCESS(
                f"\nDry run — would create/update {len(aggregated)} requirements."
            ))
            return

        self.stdout.write(self.style.SUCCESS(
            f"Requirements: {DocumentRequirement.objects.filter(company=company).count()} total "
            f"(created {created}, updated {updated})"
        ))
        self._print_matrix(company)

    def _aggregate(self):
        """Merge base + profile + country + country×profile into one dict."""
        agg = {}

        def add(country_slug, dt_slug, title, req_type, sort_order, profile_slug=None):
            key = (country_slug, dt_slug)
            if key not in agg:
                agg[key] = {
                    "title": title,
                    "type": req_type,
                    "profiles": set() if profile_slug is None else {profile_slug},
                    "sort_order": sort_order,
                }
            else:
                e = agg[key]
                # strongest requirement wins
                if LEVELS[req_type] > LEVELS[e["type"]]:
                    e["type"] = req_type
                    e["title"] = title
                e["sort_order"] = min(e["sort_order"], sort_order)
                # profile scoping
                if profile_slug is None:
                    e["profiles"] = set()               # country-wide → all
                elif e["profiles"]:
                    e["profiles"].add(profile_slug)     # additive

        countries = list(Country.objects.filter(is_active=True).values_list("slug", flat=True))

        # 1. Base
        for c in countries:
            for dt, title, rtype, order in BASE_DOCS:
                add(c, dt, title, rtype, order)

        # 2. Profile
        for prof, docs in PROFILE_DOCS.items():
            for c in countries:
                for dt, title, rtype, order in docs:
                    add(c, dt, title, rtype, order, profile_slug=prof)

        # 3. Country extras
        for c, docs in COUNTRY_EXTRAS.items():
            if c not in countries:
                continue
            for dt, title, rtype, order in docs:
                add(c, dt, title, rtype, order)

        # 4. Country × profile extras
        for c, prof_map in COUNTRY_PROFILE_EXTRAS.items():
            if c not in countries:
                continue
            for prof, docs in prof_map.items():
                for dt, title, rtype, order in docs:
                    add(c, dt, title, rtype, order, profile_slug=prof)

        return agg

    def _print_matrix(self, company):
        from visa_app.views import _get_requirements, _resolve_category_and_visa_type

        self.stdout.write("\n" + "=" * 62)
        self.stdout.write("VERIFICATION MATRIX  (profile × country → doc count)")
        self.stdout.write("=" * 62)

        header = f"  {'PROFILE':15} | " + " | ".join(f"{c:12}" for c in ["china", "india", "uae", "japan", "thailand"])
        self.stdout.write(header)
        self.stdout.write("  " + "-" * (len(header) - 2))

        for prof in PROFILE_DOCS.keys():
            profile = ApplicantProfile.objects.get(slug=prof)
            row = [f"  {prof:15} |"]
            for cslug in ["china", "india", "uae", "japan", "thailand"]:
                country = Country.objects.get(slug=cslug)
                cat, vt = _resolve_category_and_visa_type(profile, country)
                n = _get_requirements(country, cat, vt, profile, company).count()
                row.append(f" {n:^12} |")
            self.stdout.write("".join(row))

        self.stdout.write("\nSample — student + china:")
        profile = ApplicantProfile.objects.get(slug="student")
        country = Country.objects.get(slug="china")
        cat, vt = _resolve_category_and_visa_type(profile, country)
        for r in _get_requirements(country, cat, vt, profile, company):
            self.stdout.write(f"  • {r.title:45} [{r.requirement_type}]")
