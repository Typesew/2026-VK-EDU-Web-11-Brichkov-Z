"""Правая колонка: популярные теги и лучшие пользователи (ТЗ 4 ДЗ5).

Данные тяжёлые (агрегаты по большим таблицам), поэтому:
  * в redis лежит готовый результат;
  * вьюха (через контекст-процессор) сначала смотрит в кеш;
  * если кеша нет — считает прямо из БД и кладёт в кеш;
  * периодически кеш пересчитывают celery-таски (questions/tasks.py).

В кеш кладём простые словари, а не объекты моделей: так данные переживают
сериализацию в redis и не тянут за собой лишние запросы в шаблон.
"""

from collections import defaultdict
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.db.models import Sum
from django.utils import timezone

from .models import Answer, Question, Tag, default_avatar

# сколько живут данные, если таска не успела их обновить,
# задаётся в CACHES['default']['TIMEOUT'] (10 минут)

POPULAR_TAGS_CACHE_KEY = 'sidebar:popular_tags'
BEST_MEMBERS_CACHE_KEY = 'sidebar:best_members'

POPULAR_TAGS_LIMIT = 10
POPULAR_TAGS_DAYS = 90        # популярные теги — за последние 3 месяца
BEST_MEMBERS_LIMIT = 10
BEST_MEMBERS_DAYS = 7         # лучшие пользователи — за последнюю неделю


# ---------------------------------------------------------------------------
# Расчёт данных
# ---------------------------------------------------------------------------

def calculate_popular_tags(limit=POPULAR_TAGS_LIMIT, days=POPULAR_TAGS_DAYS):
    """10 тегов с самым большим числом вопросов за последние 3 месяца."""
    tags = Tag.objects.popular(days=days, limit=limit)
    return [
        {'name': tag.name, 'num_questions': tag.num_questions}
        for tag in tags
    ]


def calculate_best_members(limit=BEST_MEMBERS_LIMIT, days=BEST_MEMBERS_DAYS):
    """10 пользователей с самыми популярными вопросами/ответами за неделю.

    Рейтинг = сумма рейтингов вопросов и ответов, созданных за последнюю
    неделю. Два агрегата считаем отдельно и складываем в Python: если
    аннотировать обе связи в одном запросе, JOIN умножает строки и суммы
    получаются неверными.
    """
    since = timezone.now() - timedelta(days=days)
    reputation = defaultdict(int)

    question_sums = (
        Question.objects
        .filter(created_at__gte=since)
        .values('author_id')
        .annotate(total=Sum('rating'))
        .values_list('author_id', 'total')
    )
    for author_id, total in question_sums:
        reputation[author_id] += total or 0

    answer_sums = (
        Answer.objects
        .filter(created_at__gte=since)
        .values('author_id')
        .annotate(total=Sum('rating'))
        .values_list('author_id', 'total')
    )
    for author_id, total in answer_sums:
        reputation[author_id] += total or 0

    top = sorted(
        ((author_id, total) for author_id, total in reputation.items() if author_id),
        key=lambda item: item[1],
        reverse=True,
    )[:limit]

    users = (
        get_user_model().objects
        .filter(pk__in=[author_id for author_id, _ in top])
        .select_related('profile')
    )
    users_by_id = {user.pk: user for user in users}

    result = []
    for author_id, total in top:
        user = users_by_id.get(author_id)
        if user is None:
            continue
        # у пользователя может не оказаться профиля (например, создан давно) —
        # тогда показываем картинку-заглушку
        profile = getattr(user, 'profile', None)
        result.append({
            'username': user.username,
            'reputation': total,
            'avatar_url': profile.avatar_url if profile else default_avatar(),
        })
    return result


# ---------------------------------------------------------------------------
# Кеш: взять готовое или посчитать и положить
# ---------------------------------------------------------------------------

def get_popular_tags():
    """Популярные теги: сначала redis, при промахе — расчёт из БД."""
    data = cache.get(POPULAR_TAGS_CACHE_KEY)
    if data is None:
        data = calculate_popular_tags()
        cache.set(POPULAR_TAGS_CACHE_KEY, data)
    return data


def get_best_members():
    """Лучшие пользователи: сначала redis, при промахе — расчёт из БД."""
    data = cache.get(BEST_MEMBERS_CACHE_KEY)
    if data is None:
        data = calculate_best_members()
        cache.set(BEST_MEMBERS_CACHE_KEY, data)
    return data
