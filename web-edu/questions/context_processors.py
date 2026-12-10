"""Данные для правой колонки на всех страницах.

Контекст-процессор автоматически добавляет в каждый шаблон:
  popular_tags — популярные теги;
  best_members — пользователи с самым высоким рейтингом.

Оба списка — результат агрегирующих запросов по большой таблице,
поэтому результат кешируется на минуту: страница открывается мгновенно,
а данные всё равно остаются актуальными.
"""

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.db.models import Sum

from .models import Tag

SIDEBAR_CACHE_KEY = 'questions:sidebar'
SIDEBAR_CACHE_TIMEOUT = 60  # секунд


def _build_sidebar():
    return {
        'popular_tags': list(Tag.objects.popular(limit=12)),
        'best_members': list(
            get_user_model().objects
            .select_related('profile')
            .annotate(reputation=Sum('questions__rating'))
            .filter(reputation__isnull=False)
            .order_by('-reputation')[:4]
        ),
    }


def sidebar(request):
    data = cache.get(SIDEBAR_CACHE_KEY)
    if data is None:
        data = _build_sidebar()
        cache.set(SIDEBAR_CACHE_KEY, data, SIDEBAR_CACHE_TIMEOUT)
    return data
