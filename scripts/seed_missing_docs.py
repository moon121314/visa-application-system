from visa_app.models import DocumentType

DOC_TYPES = [
    # Personal
    ("original-passport", "Passport Copy", "personal"),
    ("passport-biodata", "Passport Biodata Copy", "personal"),
    ("passport-photograph", "Recent Passport-size Photograph", "personal"),
    ("national-id-copy", "National ID Card Copy", "personal"),
    ("birth-certificate", "Birth Certificate", "personal"),
    ("marriage-certificate", "Marriage Certificate", "personal"),
    # Financial
    ("personal-bank-statement", "Bank Statement", "financial"),
    ("bank-solvency-certificate", "Bank Solvency Certificate", "financial"),
    ("income-tax-return", "Income Tax Return", "financial"),
    ("tin-certificate", "TIN Certificate", "financial"),
    ("source-of-funds-evidence", "Proof of Funds", "financial"),
    # Employment
    ("employment-certificate", "Employment Certificate", "employment"),
    ("salary-certificate", "Salary Certificate", "employment"),
    ("noc-letter", "No Objection Certificate (NOC)", "employment"),
    # Business
    ("trade-license", "Trade License", "business"),
    ("company-letterhead", "Company Letterhead", "business"),
    ("visiting-card", "Visiting Card", "business"),
    # Student
    ("student-id-card", "Student ID Card", "student"),
    ("academic-certificates", "Academic Transcripts & Certificates", "student"),
    ("admission-letter", "Admission / Offer Letter", "student"),
    ("ielts-toefl-certificate", "IELTS / TOEFL Test Report", "student"),
    ("study-plan", "Statement of Purpose (SOP)", "student"),
    ("coe", "Certificate of Eligibility (COE)", "student"),
    # Travel
    ("itinerary", "Flight Itinerary", "travel"),
    ("hotel-reservation", "Hotel Booking", "travel"),
    ("travel-insurance", "Travel Insurance", "travel"),
    ("confirmed-air-ticket", "Confirmed Air Ticket", "travel"),
    # Medical
    ("medical-certificate", "Medical Examination Report", "medical"),
    ("tb-test-certificate", "TB Test Certificate", "medical"),
    ("health-insurance", "Health Insurance", "medical"),
    # Other
    ("invitation-letter", "Invitation Letter", "other"),
    ("previous-visa-copy", "Previous Visa Copies", "other"),
    ("police-clearance-certificate", "Police Clearance Certificate", "other"),
    ("sponsor-undertaking", "Sponsor Undertaking / Affidavit", "other"),
    ("cv", "Curriculum Vitae (CV)", "other"),
]

created = 0
for slug, name, group in DOC_TYPES:
    _, is_new = DocumentType.objects.update_or_create(
        slug=slug,
        defaults={"name": name, "document_group": group, "is_active": True},
    )
    created += int(is_new)

print(f"DocumentTypes: {DocumentType.objects.count()} total, {created} new")
