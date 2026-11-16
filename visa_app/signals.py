"""
Signals for automatic tenant resource provisioning.

Ensures every Company has a default PublicFormLink so agency staff can
immediately share a client-facing application URL after signup.
"""
from django.db.models.signals import post_save
from django.dispatch import receiver


@receiver(post_save, sender="visa_app.Company", dispatch_uid="visa_app.create_default_link")
def create_default_public_link(sender, instance, created, **kwargs):
    """
    When a new Company is created, auto-create its default PublicFormLink
    and set it as the company's default_public_link.
    """
    if not created:
        return

    # Import inside to avoid circular imports at module load time
    try:
        from .models import PublicFormLink
    except Exception:
        return

    # Skip if the Company already has a default link (safety)
    if instance.default_public_link_id:
        return

    try:
        link = PublicFormLink.objects.create(
            company=instance,
            title="Default",
            is_active=True,
        )
        # Use queryset update to avoid re-triggering save()
        sender.objects.filter(pk=instance.pk).update(default_public_link=link)
        instance.default_public_link = link
    except Exception:
        # Never let link creation break Company creation
        pass
