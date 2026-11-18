import re
import secrets
import string
from django import forms
from django.utils import timezone
from django.utils.translation import gettext_lazy as _
from django.contrib.auth import get_user_model

from .models import (
    ApplicantProfile,
    Country,
    DocumentRequirement,
    VisaCategory,
    VisaType,
    Company,
    CompanyMembership,
)

# =========================================================
# PHASE 5: ROOT ADMIN FORM
# =========================================================


class CompanyCreationForm(forms.Form):
    """
    Used by the Root Admin to create a new Agency.
    """

    company_name = forms.CharField(max_length=200, label="Company Name")
    company_email = forms.EmailField(
        max_length=200, required=False, label="Company Email"
    )
    company_phone = forms.CharField(
        max_length=30, required=False, label="Company Phone"
    )

    admin_username = forms.CharField(max_length=150, label="Admin Username")
    admin_email = forms.EmailField(
        max_length=200, required=False, label="Admin Email (Optional)"
    )

    def clean_company_name(self):
        name = self.cleaned_data.get("company_name")
        if Company.objects.filter(name__iexact=name).exists():
            raise forms.ValidationError("A company with this name already exists.")
        return name

    def clean_admin_username(self):
        username = self.cleaned_data.get("admin_username")
        User = get_user_model()
        if User.objects.filter(username__iexact=username).exists():
            raise forms.ValidationError("This username is already taken.")
        return username

    def save(self):
        User = get_user_model()

        company = Company.objects.create(
            name=self.cleaned_data["company_name"],
            email=self.cleaned_data.get("company_email", ""),
            phone=self.cleaned_data.get("company_phone", ""),
            is_active=True,
            status="active",
        )

        alphabet = string.ascii_letters + string.digits + "!@#$%^&*"
        temp_password = "".join(secrets.choice(alphabet) for _ in range(10))

        user = User.objects.create_user(
            username=self.cleaned_data["admin_username"],
            email=self.cleaned_data.get("admin_email", ""),
            password=temp_password,
        )
        user.is_staff = True
        user.save()

        CompanyMembership.objects.create(user=user, company=company, role="admin")

        return company, user, temp_password


# =========================================================
# PHASE 2B: COMPANY EDIT FORM (NEW — Stage 2)
# =========================================================


class CompanyEditForm(forms.ModelForm):
    """
    Used by Agency Owners (for their own company) and Root Admin (for any company)
    to update company profile fields. Status changes are handled separately.
    """

    class Meta:
        model = Company
        fields = ["name", "email", "phone", "address", "logo"]
        widgets = {
            "address": forms.Textarea(attrs={"rows": 3}),
        }

    def clean_name(self):
        name = self.cleaned_data.get("name")
        qs = Company.objects.filter(name__iexact=name)
        if self.instance and self.instance.pk:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise forms.ValidationError("A company with this name already exists.")
        return name


# =========================================================
# PHASE 6: COMPANY ADMIN STAFF FORM
# =========================================================


class StaffCreationForm(forms.Form):
    staff_username = forms.CharField(max_length=150, label="Staff Username")
    staff_email = forms.EmailField(
        max_length=200, required=False, label="Staff Email (Optional)"
    )

    def clean_staff_username(self):
        username = self.cleaned_data.get("staff_username")
        User = get_user_model()
        if User.objects.filter(username__iexact=username).exists():
            raise forms.ValidationError("This username is already taken.")
        return username

    def save(self, company):
        User = get_user_model()

        alphabet = string.ascii_letters + string.digits + "!@#$%^&*"
        temp_password = "".join(secrets.choice(alphabet) for _ in range(10))

        user = User.objects.create_user(
            username=self.cleaned_data["staff_username"],
            email=self.cleaned_data.get("staff_email", ""),
            password=temp_password,
        )
        user.is_staff = True
        user.save()

        CompanyMembership.objects.create(user=user, company=company, role="staff")

        return user, temp_password


# =========================================================
# EXISTING FORMS (unchanged)
# =========================================================

BD_PHONE_RE = re.compile(r"^01[3-9]\d{8}$")
BD_NID_LENGTHS = (10, 13, 17)


def _clean_bd_phone(value):
    if not value or not str(value).strip():
        raise forms.ValidationError(_("Please enter your phone number."))
    v = str(value or "").strip()
    if not re.fullmatch(r"\d{11}", v):
        raise forms.ValidationError(_("Phone must be exactly 11 digits."))
    if not BD_PHONE_RE.fullmatch(v):
        raise forms.ValidationError(_("Phone must start with 013–019."))
    return v


def _validate_bd_nid(value, label=_("National ID")):
    v = str(value or "").strip()
    if not v:
        raise forms.ValidationError(_("%(label)s is required.") % {"label": label})
    if not re.fullmatch(r"[0-9]+", v):
        raise forms.ValidationError(
            _("%(label)s must contain digits only.") % {"label": label}
        )
    if len(v) not in BD_NID_LENGTHS:
        raise forms.ValidationError(
            _("%(label)s must be exactly 10, 13, or 17 digits.") % {"label": label}
        )
    if v.startswith("0"):
        raise forms.ValidationError(
            _("%(label)s cannot start with 0.") % {"label": label}
        )
    if len(set(v)) == 1:
        raise forms.ValidationError(
            _("%(label)s cannot be all the same digit.") % {"label": label}
        )
    return v


def _validate_dob(value):
    if not value:
        raise forms.ValidationError(_("Please enter your date of birth."))
    today = timezone.now().date()
    if value > today:
        raise forms.ValidationError(_("Date of birth cannot be in the future."))
    if (today - value).days < 365:
        raise forms.ValidationError(_("Applicant must be at least 1 year old."))
    if value.year < 1900:
        raise forms.ValidationError(_("Please enter a realistic date of birth."))
    return value


def _validate_passport(value):
    v = re.sub(r"[\s\-]", "", str(value or "")).upper()
    if not v:
        raise forms.ValidationError(_("Please enter your passport number."))
    if not re.fullmatch(r"[A-Z0-9]{6,20}", v):
        raise forms.ValidationError(_("Passport number must be 6-20 letters/digits."))
    return v


def _validate_name(value, label=_("name")):
    v = " ".join(str(value or "").split())
    if not v:
        raise forms.ValidationError(
            _("Please enter your %(label)s.") % {"label": label}
        )
    if len(v) < 2:
        raise forms.ValidationError(_("%(label)s is too short.") % {"label": label})
    if len(v) > 100:
        raise forms.ValidationError(_("%(label)s is too long.") % {"label": label})
    return v


def _year_choices(start=1970, forward=10):
    this_year = timezone.now().year
    return [("", _("Select year"))] + [
        (str(y), str(y)) for y in range(start, this_year + forward + 1)
    ]


YEAR_CHOICES = _year_choices()
DATE_ATTRS = {
    "placeholder": _("YYYY-MM-DD"),
    "inputmode": "numeric",
    "maxlength": "10",
    "data-datepicker": "true",
}
PHONE_ATTRS = {
    "type": "text",
    "placeholder": "01712345678",
    "inputmode": "numeric",
    "maxlength": "11",
    "pattern": "01[3-9][0-9]{8}",
    "autocomplete": "tel",
    "data-numeric": "true",
    "data-max-digits": "11",
}
NID_ATTRS = {
    "placeholder": _("10, 13, or 17 digits"),
    "inputmode": "numeric",
    "maxlength": "17",
    "pattern": "[0-9]{10}|[0-9]{13}|[0-9]{17}",
    "data-numeric": "true",
    "data-max-digits": "17",
}


class VisaApplicationForm(forms.Form):
    profile = forms.ModelChoiceField(
        queryset=ApplicantProfile.objects.filter(is_active=True),
        empty_label=None,
        widget=forms.HiddenInput,
    )
    country = forms.ModelChoiceField(
        queryset=Country.objects.filter(is_active=True),
        empty_label=_("Select destination country"),
    )
    full_name = forms.CharField(
        max_length=150,
        label=_("Full Name"),
        widget=forms.TextInput(attrs={"placeholder": _("Full name as on passport")}),
    )
    passport_number = forms.CharField(
        max_length=20,
        required=True,
        label=_("Passport Number"),
        widget=forms.TextInput(attrs={"placeholder": "e.g. A12345678"}),
    )
    phone = forms.CharField(
        max_length=11,
        min_length=11,
        label=_("Phone Number"),
        widget=forms.TextInput(attrs=PHONE_ATTRS),
    )
    email = forms.EmailField(
        max_length=200,
        required=False,
        label=_("Email Address"),
        widget=forms.EmailInput(attrs={"placeholder": "you@example.com (optional)"}),
    )
    national_id_number = forms.CharField(
        max_length=17,
        required=True,
        label=_("National ID Number"),
        widget=forms.TextInput(attrs=NID_ATTRS),
    )
    gender = forms.ChoiceField(
        required=True,
        label=_("Gender"),
        choices=[
            ("", _("Select gender")),
            ("male", _("Male")),
            ("female", _("Female")),
            ("other", _("Other")),
        ],
    )
    date_of_birth = forms.DateField(
        required=True,
        label=_("Date of Birth"),
        input_formats=["%Y-%m-%d"],
        widget=forms.TextInput(attrs=DATE_ATTRS),
    )
    father_name = forms.CharField(
        max_length=200, required=True, label=_("Father's Name")
    )
    father_dob = forms.DateField(
        required=True,
        label=_("Father's Date of Birth"),
        input_formats=["%Y-%m-%d"],
        widget=forms.TextInput(attrs=DATE_ATTRS),
    )
    mother_name = forms.CharField(
        max_length=200, required=True, label=_("Mother's Name")
    )
    mother_dob = forms.DateField(
        required=True,
        label=_("Mother's Date of Birth"),
        input_formats=["%Y-%m-%d"],
        widget=forms.TextInput(attrs=DATE_ATTRS),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        qs = Country.objects.filter(is_active=True).order_by("sort_order", "name")
        self.fields["country"].choices = [("", _("Select destination country"))] + [
            (c.pk, c.name) for c in qs
        ]

    def clean_phone(self):
        return _clean_bd_phone(self.cleaned_data.get("phone"))

    def clean_date_of_birth(self):
        return _validate_dob(self.cleaned_data.get("date_of_birth"))

    def clean_passport_number(self):
        return _validate_passport(self.cleaned_data.get("passport_number"))

    def clean_father_name(self):
        return _validate_name(self.cleaned_data.get("father_name"), _("father's name"))

    def clean_mother_name(self):
        return _validate_name(self.cleaned_data.get("mother_name"), _("mother's name"))

    def clean_national_id_number(self):
        return _validate_bd_nid(
            self.cleaned_data.get("national_id_number"), _("National ID")
        )


class ChinaPersonalInformationForm(forms.Form):
    marital_status = forms.ChoiceField(
        required=False,
        label=_("Marital Status"),
        choices=[
            ("", _("Select marital status")),
            ("single", _("Single")),
            ("married", _("Married")),
            ("divorced", _("Divorced")),
            ("widowed", _("Widowed")),
            ("separated", _("Separated")),
        ],
        initial="single",
    )
    has_children = forms.ChoiceField(
        required=False,
        label=_("Do you have any children?"),
        choices=[("yes", _("Yes")), ("no", _("No"))],
        initial="no",
    )
    employer_name = forms.CharField(
        max_length=200, required=False, label=_("Employer Name")
    )
    employer_address = forms.CharField(
        required=False,
        label=_("Employer Address"),
        widget=forms.Textarea(attrs={"rows": 2}),
    )
    employment_start_date = forms.DateField(
        required=False,
        label=_("Start Date"),
        input_formats=["%Y-%m-%d"],
        widget=forms.TextInput(attrs=DATE_ATTRS),
    )
    employer_contact_number = forms.CharField(
        max_length=30, required=False, label=_("Employer Contact")
    )
    china_designation = forms.CharField(
        max_length=150, required=False, label=_("Designation")
    )
    supervisor_name = forms.CharField(
        max_length=150, required=False, label=_("Supervisor Name")
    )
    supervisor_phone = forms.CharField(
        max_length=30, required=False, label=_("Supervisor Phone")
    )
    city_to_stay = forms.CharField(
        max_length=150, required=False, label=_("City to Stay")
    )
    arrival_date = forms.DateField(
        required=False,
        label=_("Arrival Date"),
        input_formats=["%Y-%m-%d"],
        widget=forms.TextInput(attrs=DATE_ATTRS),
    )
    departure_date = forms.DateField(
        required=False,
        label=_("Departure Date"),
        input_formats=["%Y-%m-%d"],
        widget=forms.TextInput(attrs=DATE_ATTRS),
    )
    max_days_to_stay = forms.IntegerField(
        required=False, label=_("Max Days"), min_value=1
    )
    edu_high_years_from = forms.ChoiceField(
        required=False, choices=YEAR_CHOICES, label=_("Start Year")
    )
    edu_high_years_to = forms.ChoiceField(
        required=False, choices=YEAR_CHOICES, label=_("End Year")
    )
    edu_high_institution = forms.CharField(
        max_length=200, required=False, label=_("School")
    )
    edu_high_major = forms.CharField(max_length=200, required=False, label=_("Major"))
    edu_college_years_from = forms.ChoiceField(
        required=False, choices=YEAR_CHOICES, label=_("Start Year")
    )
    edu_college_years_to = forms.ChoiceField(
        required=False, choices=YEAR_CHOICES, label=_("End Year")
    )
    edu_college_institution = forms.CharField(
        max_length=200, required=False, label=_("College")
    )
    edu_college_major = forms.CharField(
        max_length=200, required=False, label=_("Major")
    )
    edu_last_years_from = forms.ChoiceField(
        required=False, choices=YEAR_CHOICES, label=_("Start Year")
    )
    edu_last_years_to = forms.ChoiceField(
        required=False, choices=YEAR_CHOICES, label=_("End Year")
    )
    edu_last_institution = forms.CharField(
        max_length=200, required=False, label=_("Institution")
    )
    edu_last_major = forms.CharField(max_length=200, required=False, label=_("Major"))
    father_nationality = forms.CharField(
        max_length=80, required=False, label=_("Nationality")
    )
    mother_nationality = forms.CharField(
        max_length=80, required=False, label=_("Nationality")
    )
    spouse_name = forms.CharField(
        max_length=200, required=False, label=_("Spouse Name")
    )
    spouse_nationality = forms.CharField(
        max_length=80, required=False, label=_("Spouse Nationality")
    )
    spouse_dob = forms.DateField(
        required=False,
        label=_("Spouse DOB"),
        input_formats=["%Y-%m-%d"],
        widget=forms.TextInput(attrs=DATE_ATTRS),
    )

    def clean(self):
        cleaned_data = super().clean()
        if not cleaned_data.get("marital_status"):
            cleaned_data["marital_status"] = "single"
        if not cleaned_data.get("has_children"):
            cleaned_data["has_children"] = "no"
        return cleaned_data

    def to_models(self, application, post_data):
        from datetime import datetime
        from .models import ChinaPersonalInformation, EducationRecord, FamilyMember

        info, _ = ChinaPersonalInformation.objects.update_or_create(
            application=application,
            defaults={
                "employer_name": self.cleaned_data.get("employer_name", "") or "",
                "employer_address": self.cleaned_data.get("employer_address", "") or "",
                "employment_start_date": self.cleaned_data.get("employment_start_date"),
                "employer_contact_number": self.cleaned_data.get(
                    "employer_contact_number", ""
                )
                or "",
                "designation": self.cleaned_data.get("china_designation", "") or "",
                "supervisor_name": self.cleaned_data.get("supervisor_name", "") or "",
                "supervisor_phone": self.cleaned_data.get("supervisor_phone", "") or "",
                "city_to_stay": self.cleaned_data.get("city_to_stay", "") or "",
                "arrival_date": self.cleaned_data.get("arrival_date"),
                "departure_date": self.cleaned_data.get("departure_date"),
                "max_days_to_stay": self.cleaned_data.get("max_days_to_stay"),
            },
        )

        edu_map = {
            "high_school": (
                "edu_high_years_from",
                "edu_high_years_to",
                "edu_high_institution",
                "edu_high_major",
            ),
            "college": (
                "edu_college_years_from",
                "edu_college_years_to",
                "edu_college_institution",
                "edu_college_major",
            ),
            "last_education": (
                "edu_last_years_from",
                "edu_last_years_to",
                "edu_last_institution",
                "edu_last_major",
            ),
        }
        for level, (yf, yt, inst, mj) in edu_map.items():
            if any(self.cleaned_data.get(k) for k in (yf, yt, inst, mj)):
                EducationRecord.objects.update_or_create(
                    china_info=info,
                    level=level,
                    defaults={
                        "years_from": self.cleaned_data.get(yf) or None,
                        "years_to": self.cleaned_data.get(yt) or None,
                        "institution_name": self.cleaned_data.get(inst, "") or "",
                        "major": self.cleaned_data.get(mj, "") or "",
                    },
                )

        FamilyMember.objects.update_or_create(
            china_info=info,
            relation="father",
            sort_order=0,
            defaults={
                "name": application.father_name or "",
                "nationality": self.cleaned_data.get("father_nationality", "") or "",
                "date_of_birth": application.father_dob,
                "is_applicable": True,
            },
        )
        FamilyMember.objects.update_or_create(
            china_info=info,
            relation="mother",
            sort_order=0,
            defaults={
                "name": application.mother_name or "",
                "nationality": self.cleaned_data.get("mother_nationality", "") or "",
                "date_of_birth": application.mother_dob,
                "is_applicable": True,
            },
        )

        if application.marital_status == "married":
            FamilyMember.objects.update_or_create(
                china_info=info,
                relation="spouse",
                sort_order=0,
                defaults={
                    "name": self.cleaned_data.get("spouse_name", "") or "",
                    "nationality": self.cleaned_data.get("spouse_nationality", "")
                    or "",
                    "date_of_birth": self.cleaned_data.get("spouse_dob"),
                    "is_applicable": True,
                },
            )
        else:
            FamilyMember.objects.filter(china_info=info, relation="spouse").update(
                is_applicable=False
            )

        if application.has_children:
            child_indexes = sorted(
                set(
                    int(m.group(1))
                    for key in post_data
                    if (m := re.match(r"^child_name_(\d+)$", key))
                )
            )
            used_sort_orders = []
            for sort_order, idx in enumerate(child_indexes):
                name = (post_data.get(f"child_name_{idx}") or "").strip()
                dob_str = (post_data.get(f"child_dob_{idx}") or "").strip()
                nationality = (post_data.get(f"child_nationality_{idx}") or "").strip()
                dob = None
                if dob_str:
                    try:
                        dob = datetime.strptime(dob_str, "%Y-%m-%d").date()
                    except ValueError:
                        pass
                if not (name or dob or nationality):
                    continue
                FamilyMember.objects.update_or_create(
                    china_info=info,
                    relation="child",
                    sort_order=sort_order,
                    defaults={
                        "name": name,
                        "nationality": nationality,
                        "date_of_birth": dob,
                        "is_applicable": True,
                    },
                )
                used_sort_orders.append(sort_order)
            FamilyMember.objects.filter(china_info=info, relation="child").exclude(
                sort_order__in=used_sort_orders
            ).update(is_applicable=False)
        else:
            FamilyMember.objects.filter(china_info=info, relation="child").update(
                is_applicable=False
            )


class DocumentRequirementForm(forms.ModelForm):
    class Meta:
        model = DocumentRequirement
        fields = [
            "country",
            "visa_type",
            "category",
            "title",
            "description",
            "document_type",
            "requirement_type",
            "conditional_instructions",
            "required_for_profiles",
            "allowed_extensions",
            "max_file_size_kb",
            "sort_order",
            "is_active",
            "visible_to_client",
            "requires_sponsor",
            "requires_children",
            "requires_marital_status",
        ]
        widgets = {
            "description": forms.Textarea(attrs={"rows": 2}),
            "required_for_profiles": forms.CheckboxSelectMultiple(),
        }
# =========================================================
# STAGE 4: PUBLIC FORM LINK FORM
# =========================================================


class PublicFormLinkForm(forms.ModelForm):
    """
    Create/edit a public application link.
    Token is generated automatically; not part of the form.
    """

    class Meta:
        from .models import PublicFormLink

        model = PublicFormLink
        fields = ["title", "is_active", "expires_at", "countries", "categories"]
        widgets = {
            "title": forms.TextInput(attrs={"placeholder": "e.g. Student Intake 2027"}),
            "expires_at": forms.DateTimeInput(attrs={"type": "datetime-local"}),
            "countries": forms.CheckboxSelectMultiple(),
            "categories": forms.CheckboxSelectMultiple(),
        }
        labels = {
            "title": "Link Title",
            "is_active": "Link active",
            "expires_at": "Expires at (optional)",
            "countries": "Restrict to these countries (leave blank = all allowed)",
            "categories": "Restrict to these visa categories (leave blank = all allowed)",
        }

    def clean_expires_at(self):
        from django.utils import timezone

        expires_at = self.cleaned_data.get("expires_at")
        if expires_at and expires_at <= timezone.now():
            raise forms.ValidationError("Expiry must be in the future.")
        return expires_at
