from django.conf import settings
from django.db import models
from django.db.models.signals import post_save
from django.dispatch import receiver

ADMIN, OFFICER, VIEWER = "admin", "officer", "viewer"


class Profile(models.Model):
    ROLES = [
        (ADMIN, "Msimamizi (Admin)"),
        (OFFICER, "Afisa wa nyaraka"),
        (VIEWER, "Mtazamaji"),
    ]
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="profile")
    role = models.CharField("Jukumu", max_length=10, choices=ROLES, default=VIEWER)
    department = models.CharField("Idara / Kitengo", max_length=120, blank=True)
    phone = models.CharField("Simu", max_length=30, blank=True)

    def __str__(self):
        return f"{self.user} ({self.get_role_display()})"


def user_role(user):
    """Jukumu la mtumiaji: superuser huchukuliwa kama admin."""
    if not user or not user.is_authenticated:
        return None
    if user.is_superuser:
        return ADMIN
    profile = getattr(user, "profile", None)
    return profile.role if profile else VIEWER


@receiver(post_save, sender=settings.AUTH_USER_MODEL)
def create_profile(sender, instance, created, **kwargs):
    if created:
        Profile.objects.get_or_create(
            user=instance, defaults={"role": ADMIN if instance.is_superuser else VIEWER}
        )
