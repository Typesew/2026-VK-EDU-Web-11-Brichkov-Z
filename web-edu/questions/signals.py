"""Сигналы приложения questions."""

from django.conf import settings
from django.db.models.signals import post_save
from django.dispatch import receiver

from .models import Profile


@receiver(post_save, sender=settings.AUTH_USER_MODEL)
def create_profile_for_new_user(sender, instance, created, **kwargs):
    """У каждого пользователя сразу есть профиль.

    Без этого обращение к user.profile у свежесозданного пользователя
    (например, суперпользователя из createsuperuser) падало бы с ошибкой.
    """
    if created:
        Profile.objects.get_or_create(user=instance)
