"""Настройка Celery для проекта AskMe.

Настройки берутся из django.conf:settings с префиксом CELERY_,
поэтому всё, что начинается на CELERY_, живёт в app/settings.py.

  celery -A app worker -l info     # обработчик задач
  celery -A app beat -l info       # планировщик (redbeat, расписание в redis)
"""

import os

from celery import Celery

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'app.settings')

app = Celery('askme')
app.config_from_object('django.conf:settings', namespace='CELERY')
app.autodiscover_tasks()
