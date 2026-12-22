from visa_app.models import Company, ApplicantProfile, Country
from visa_app.views import _get_requirements, _resolve_category_and_visa_type

c  = Company.objects.get(slug="default-agency")
for prof_slug in ["student", "business-owner", "employee"]:
    for c_slug in ["china", "india", "uae"]:
        p  = ApplicantProfile.objects.get(slug=prof_slug)
        co = Country.objects.get(slug=c_slug)
        cat, vt = _resolve_category_and_visa_type(p, co)
        reqs = _get_requirements(co, cat, vt, p, c)
        print(f"\n{prof_slug:15} + {c_slug:10} -> {reqs.count()} docs")
        for r in reqs:
            print(f"  [{r.pk:3}] {r.title:45} [{r.requirement_type}]")
