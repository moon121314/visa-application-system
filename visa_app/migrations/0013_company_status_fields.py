from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("visa_app", "0012_company_alter_country_region_and_more"),
    ]

    operations = [
        migrations.AddField(
            model_name="company",
            name="status",
            field=models.CharField(
                max_length=20,
                choices=[
                    ("active", "Active"),
                    ("suspended", "Suspended"),
                    ("archived", "Archived"),
                ],
                default="active",
            ),
        ),
        migrations.AddField(
            model_name="company",
            name="suspended_at",
            field=models.DateTimeField(null=True, blank=True),
        ),
        migrations.AddField(
            model_name="company",
            name="suspension_reason",
            field=models.TextField(blank=True),
        ),
        migrations.AddField(
            model_name="company",
            name="archived_at",
            field=models.DateTimeField(null=True, blank=True),
        ),
    ]
