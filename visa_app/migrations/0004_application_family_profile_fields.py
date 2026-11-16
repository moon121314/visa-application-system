from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("visa_app", "0003_application_father_nid_application_mother_nid"),
    ]

    operations = [
        # Application: family + sponsorship + profile fields
        migrations.AddField("application", "has_children", models.BooleanField(default=False)),
        migrations.AddField("application", "number_of_children", models.PositiveIntegerField(default=0)),
        migrations.AddField("application", "is_sponsored", models.BooleanField(default=False)),
        migrations.AddField("application", "institution_name", models.CharField(blank=True, max_length=200)),
        migrations.AddField("application", "student_id", models.CharField(blank=True, max_length=60)),
        migrations.AddField("application", "course", models.CharField(blank=True, max_length=200)),
        migrations.AddField("application", "academic_year", models.CharField(blank=True, max_length=50)),
        migrations.AddField("application", "employment_start_date", models.DateField(blank=True, null=True)),
        migrations.AddField("application", "business_name", models.CharField(blank=True, max_length=200)),
        migrations.AddField("application", "business_type", models.CharField(blank=True, max_length=100)),
        migrations.AddField("application", "trade_license_number", models.CharField(blank=True, max_length=100)),
        migrations.AddField("application", "business_registration", models.CharField(blank=True, max_length=100)),
        migrations.AddField("application", "business_address", models.TextField(blank=True)),
        # DocumentRequirement: condition flags
        migrations.AddField("documentrequirement", "requires_sponsor", models.BooleanField(default=False)),
        migrations.AddField("documentrequirement", "requires_children", models.BooleanField(default=False)),
        migrations.AddField(
            "documentrequirement", "requires_marital_status",
            models.CharField(
                blank=True, max_length=20,
                choices=[("", "Any"), ("single", "Single"), ("married", "Married"),
                         ("divorced", "Divorced"), ("widowed", "Widowed"), ("separated", "Separated")],
            ),
        ),
    ]