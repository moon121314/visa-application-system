from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("visa_app", "0006_alter_applicantprofile_options_and_more"),
    ]

    operations = [
        migrations.AddField(
            model_name="application",
            name="father_dob",
            field=models.DateField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name="application",
            name="mother_dob",
            field=models.DateField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name="documentrequirement",
            name="visible_to_client",
            field=models.BooleanField(default=True),
        ),
        migrations.AlterField(
            model_name="application",
            name="email",
            field=models.EmailField(blank=True, max_length=200),
        ),
    ]