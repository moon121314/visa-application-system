from django.db import migrations


class Migration(migrations.Migration):
    """Join the two existing 0020 migration branches without changing data."""

    dependencies = [
        ("visa_app", "0020_alter_company_is_active_alter_company_status"),
        ("visa_app", "0020_applicantprofile_default_category_and_more"),
    ]

    operations = []
