"""Фоновые и периодические задачи Celery (ТЗ 3–6 ДЗ5).

* recalculate_popular_tags / recalculate_best_members — периодические
  пересчёты кеша правой колонки (celerybeat, расписание в app/settings.py);
* publish_new_answer — отправка сообщения в Centrifugo при новом ответе;
* send_new_answer_email — письмо автору вопроса о новом ответе.

Тяжёлая работа не делается во вьюхе: она лишь ставит задачи в очередь.
"""

import logging

from celery import shared_task
from django.conf import settings
from django.core.cache import cache
from django.core.mail import send_mail
from django.template.loader import render_to_string

from . import centrifugo
from .models import Answer
from .sidebar import (
    BEST_MEMBERS_CACHE_KEY,
    POPULAR_TAGS_CACHE_KEY,
    calculate_best_members,
    calculate_popular_tags,
)

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Периодические задачи: пересчёт кеша правой колонки (ТЗ 4)
# ---------------------------------------------------------------------------

@shared_task
def recalculate_popular_tags():
    """Пересчитывает список популярных тегов и кладёт его в redis."""
    data = calculate_popular_tags()
    cache.set(POPULAR_TAGS_CACHE_KEY, data)
    return len(data)


@shared_task
def recalculate_best_members():
    """Пересчитывает список лучших пользователей и кладёт его в redis."""
    data = calculate_best_members()
    cache.set(BEST_MEMBERS_CACHE_KEY, data)
    return len(data)


# ---------------------------------------------------------------------------
# Новый ответ: сообщение в centrifugo (ТЗ 5)
# ---------------------------------------------------------------------------

@shared_task
def publish_new_answer(answer_id):
    """Отправляет новый ответ в канал вопроса через Centrifugo."""
    try:
        answer = (
            Answer.objects
            .select_related('question', 'author', 'author__profile')
            .get(pk=answer_id)
        )
    except Answer.DoesNotExist:
        logger.warning('publish_new_answer: ответ %s не найден', answer_id)
        return False

    # карточку ответа рендерим тем же партиалом, что и страница
    html = render_to_string('questions/partials/answer.html', {
        'answer': answer,
        'question': answer.question,
        'user_votes': {},
        'is_question_author': False,
    })

    centrifugo.publish(
        centrifugo.question_channel(answer.question_id),
        {
            'answer_id': answer.pk,
            'answers_count': answer.question.answers_count,
            'html': html,
        },
    )
    return True


# ---------------------------------------------------------------------------
# Новый ответ: письмо автору вопроса (ТЗ 6)
# ---------------------------------------------------------------------------

@shared_task
def send_new_answer_email(answer_id):
    """Отправляет письмо автору вопроса о новом ответе."""
    try:
        answer = (
            Answer.objects
            .select_related('question__author', 'author')
            .get(pk=answer_id)
        )
    except Answer.DoesNotExist:
        logger.warning('send_new_answer_email: ответ %s не найден', answer_id)
        return False

    question = answer.question
    recipient = question.author

    if not recipient.email:
        logger.info('у автора вопроса %s нет email', question.pk)
        return False
    if recipient.pk == answer.author_id:
        logger.info('автор ответил на свой вопрос — письмо не отправляем')
        return False

    send_mail(
        subject=f'Новый ответ на ваш вопрос: {question.title[:60]}',
        message=render_to_string('questions/email/new_answer.txt', {
            'question': question,
            'answer': answer,
            'site_name': 'AskMe',
        }),
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=[recipient.email],
        fail_silently=False,
    )
    return True
