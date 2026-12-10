"""Валидаторы загружаемых файлов (ТЗ 7).

Проверка на бэкенде обязательна: браузерное ограничение `accept="image/*"`
легко обойти, а файл в MEDIA_ROOT должен попадать только проверенный.
"""

import os

from django.core.exceptions import ValidationError

AVATAR_MAX_SIZE = 2 * 1024 * 1024          # 2 МБ
AVATAR_EXTENSIONS = {'.png', '.jpg', '.jpeg', '.gif', '.webp'}


def validate_avatar(file):
    """Проверяет расширение и размер аватара."""
    extension = os.path.splitext(file.name)[1].lower()
    if extension not in AVATAR_EXTENSIONS:
        allowed = ', '.join(sorted(AVATAR_EXTENSIONS))
        raise ValidationError(f'Недопустимый формат файла. Разрешены: {allowed}.')

    if file.size > AVATAR_MAX_SIZE:
        limit = AVATAR_MAX_SIZE // (1024 * 1024)
        raise ValidationError(f'Файл больше {limit} МБ.')
