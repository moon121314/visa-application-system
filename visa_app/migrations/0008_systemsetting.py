from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("visa_app", "0007_application_father_dob_mother_dob_visible_to_client"),
    ]

    operations = [
        migrations.CreateModel(
            name="SystemSetting",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("show_documents_section", models.BooleanField(default=True, help_text="If unchecked, the entire Documents step will be hidden from the public application form.")),
            ],
            options={
                "verbose_name": "System Setting",
                "verbose_name_plural": "System Settings",
            },
        ),
    ]