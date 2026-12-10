"""Пакет настроек проекта.

Celery подключается здесь, чтобы декоратор @shared_task в приложениях
находил настроенное приложение, а команды `celery -A app ...` работали.
"""

from .celery import app as celery_app

__all__ = ('celery_app',)
