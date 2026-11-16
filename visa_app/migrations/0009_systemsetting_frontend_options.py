from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("visa_app", "0008_systemsetting"),
    ]

    operations = [
        migrations.AddField(
            model_name="systemsetting",
            name="show_china_section",
            field=models.BooleanField(
                default=True,
                help_text="If unchecked, the China additional info step will be hidden even when China is selected.",
            ),
        ),
        migrations.AddField(
            model_name="systemsetting",
            name="custom_form_notice",
            field=models.TextField(
                blank=True,
                help_text="Optional custom HTML/text shown at the top of the application form. Leave blank to hide.",
            ),
        ),
        migrations.AddField(
            model_name="systemsetting",
            name="custom_confirmation_notice",
            field=models.TextField(
                blank=True,
                help_text="Optional custom HTML/text shown on the submission confirmation page. Leave blank to hide.",
            ),
        ),
    ]