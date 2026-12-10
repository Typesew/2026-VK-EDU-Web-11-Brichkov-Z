"""Модели приложения questions.

Схема (см. hw_3/db-schema/schema.png):

    User 1—1 Profile
    User 1—N Question        Question N—M Tag
    User 1—N Answer          Question 1—N Answer
    User, Question 1—N QuestionLike
    User, Answer   1—N AnswerLike

Пользователь — встроенная модель django.contrib.auth.models.User,
дополнительные поля лежат в Profile (связь один к одному).
"""

import math
import os
import uuid
from datetime import timedelta

from django.conf import settings
from django.contrib.postgres.indexes import GinIndex
from django.contrib.postgres.search import SearchQuery, SearchRank, SearchVector
from django.db import models
from django.db.models import Count, F, Sum, Value
from django.db.models.functions import Coalesce
from django.templatetags.static import static
from django.utils import timezone
from django.urls import reverse


# конфигурация полнотекстового поиска (русский словарь PostgreSQL)
SEARCH_CONFIG = 'russian'


def default_avatar():
    """Картинка-заглушка для пользователей без загруженного аватара."""
    return static('questions/img/avatar-ip.svg')


def avatar_upload_to(instance, filename):
    """Уникальное имя файла аватара.

    Имя из формы не используется: иначе путь к картинке можно было бы
    угадать (перебрать) и подставить чужой файл. Расширение сохраняем,
    чтобы браузер и сервер понимали тип файла.
    """
    extension = os.path.splitext(filename)[1].lower()
    return f'avatars/{uuid.uuid4().hex}{extension}'


# ---------------------------------------------------------------------------
# Профиль пользователя
# ---------------------------------------------------------------------------

class Profile(models.Model):
    """Дополнительные поля пользователя (ТЗ 3.1: связь один к одному)."""

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='profile',
        verbose_name='пользователь',
    )
    avatar = models.ImageField('аватар', upload_to=avatar_upload_to, blank=True)
    bio = models.TextField('о себе', blank=True)

    class Meta:
        verbose_name = 'профиль'
        verbose_name_plural = 'профили'

    def __str__(self):
        return f'Профиль {self.user.username}'

    @property
    def avatar_url(self):
        """Ссылка на аватар: загруженный файл или картинка-заглушка.

        Логика вывода данных живёт в модели, а не в шаблоне (ТЗ 4).
        """
        if self.avatar:
            return self.avatar.url
        return default_avatar()


# ---------------------------------------------------------------------------
# Теги
# ---------------------------------------------------------------------------

class TagManager(models.Manager):
    def popular(self, days=90, limit=10):
        """Популярные теги: больше всего вопросов за последние `days` дней.

        Используется в кеше правой колонки (ТЗ 4 ДЗ5): 10 тегов за 3 месяца.
        """
        since = timezone.now() - timedelta(days=days)
        return (
            self.get_queryset()
            .filter(questions__created_at__gte=since, questions__is_active=True)
            .annotate(num_questions=Count('questions'))
            .order_by('-num_questions', 'name')[:limit]
        )


class Tag(models.Model):
    name = models.CharField('название', max_length=50, unique=True)
    created_at = models.DateTimeField('создан', default=timezone.now, db_index=True)

    objects = TagManager()

    class Meta:
        verbose_name = 'тег'
        verbose_name_plural = 'теги'
        ordering = ['name']

    def __str__(self):
        return self.name

    def get_absolute_url(self):
        return reverse('tag', kwargs={'tag_name': self.name})


# ---------------------------------------------------------------------------
# Вопросы
# ---------------------------------------------------------------------------

class QuestionManager(models.Manager):
    """Типовые выборки вопросов (ТЗ 3.1 и 4).

    Managers описывают «какие бывают вопросы», а не «как выглядит страница»:
    благодаря этому во вьюхах не остаётся кода бизнес-логики.
    """

    def get_queryset(self):
        # автора и его профиль тянем одним JOIN, теги — отдельным prefetch,
        # чтобы в шаблоне не было запроса на каждую карточку (N+1).
        return (
            super().get_queryset()
            .select_related('author', 'author__profile')
            .prefetch_related('tags')
        )

    def new(self):
        """Новые вопросы — самые свежие сверху."""
        return self.get_queryset().filter(is_active=True).order_by('-created_at')

    def hot(self):
        """«Лучшие» вопросы — по рейтингу, затем по дате."""
        return self.get_queryset().filter(is_active=True).order_by('-rating', '-created_at')

    def search(self, query):
        """Полнотекстовый поиск по заголовку и тексту вопроса (ТЗ 7 ДЗ5).

        Используется `to_tsvector @@ plainto_tsquery`, а не LIKE/ILIKE:
        запрос опирается на GIN-индекс question_search_idx.
        """
        query = (query or '').strip()
        if not query:
            return self.get_queryset().none()

        vector = SearchVector('title', 'text', config=SEARCH_CONFIG)
        search_query = SearchQuery(query, config=SEARCH_CONFIG)

        return (
            self.get_queryset()
            .filter(is_active=True)
            .annotate(search=vector, rank=SearchRank(vector, search_query))
            .filter(search=search_query)
            .order_by('-rank', '-created_at')
        )

    def by_tag(self, tag_name):
        """Вопросы с указанным тегом."""
        return (
            self.get_queryset()
            .filter(is_active=True, tags__name__iexact=tag_name)
            .order_by('-created_at')
        )


class Question(models.Model):
    title = models.CharField('заголовок', max_length=200)
    text = models.TextField('текст вопроса')
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='questions',
        verbose_name='автор',
    )
    tags = models.ManyToManyField(
        Tag,
        related_name='questions',
        blank=True,
        verbose_name='теги',
    )
    # Денормализованные счётчики: считаются при изменении лайков и ответов.
    # Без них список вопросов пришлось бы каждый раз агрегировать по
    # миллиону ответов и двум миллионам лайков.
    rating = models.IntegerField('рейтинг', default=0, db_index=True)
    answers_count = models.PositiveIntegerField('количество ответов', default=0)
    is_active = models.BooleanField('активен', default=True)
    created_at = models.DateTimeField('создан', default=timezone.now, db_index=True)

    objects = QuestionManager()

    class Meta:
        verbose_name = 'вопрос'
        verbose_name_plural = 'вопросы'
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['-rating', '-created_at'], name='question_hot_idx'),
            # полнотекстовый GIN-индекс (ТЗ 7 ДЗ5). Тот же набор полей и та же
            # конфигурация должны использоваться и в запросе — тогда PostgreSQL
            # берёт индекс, а не сканирует таблицу.
            GinIndex(
                SearchVector('title', 'text', config=SEARCH_CONFIG),
                name='question_search_idx',
            ),
        ]

    def __str__(self):
        return self.title[:80]

    def get_absolute_url(self):
        """Полный путь к вопросу (ТЗ 4: логика пути — в модели)."""
        return reverse('question', kwargs={'question_id': self.pk})

    def recalculate_rating(self):
        """Пересчитать рейтинг по лайкам (дёшево, вызывается редко)."""
        total = self.likes.aggregate(total=Coalesce(Sum('value'), Value(0)))['total']
        Question.objects.filter(pk=self.pk).update(rating=total)
        self.rating = total
        return total


# ---------------------------------------------------------------------------
# Ответы
# ---------------------------------------------------------------------------

class Answer(models.Model):
    # сколько ответов показываем на одной странице
    PAGE_SIZE = 5

    question = models.ForeignKey(
        Question,
        on_delete=models.CASCADE,
        related_name='answers',
        verbose_name='вопрос',
    )
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='answers',
        verbose_name='автор',
    )
    text = models.TextField('текст ответа')
    is_correct = models.BooleanField('правильный ответ', default=False)
    rating = models.IntegerField('рейтинг', default=0)
    created_at = models.DateTimeField('создан', default=timezone.now, db_index=True)

    class Meta:
        verbose_name = 'ответ'
        verbose_name_plural = 'ответы'
        ordering = ['-is_correct', '-rating', 'created_at']

    def __str__(self):
        return self.text[:60]

    def save(self, *args, **kwargs):
        is_new = self.pk is None
        super().save(*args, **kwargs)
        if is_new:
            Question.objects.filter(pk=self.question_id).update(
                answers_count=F('answers_count') + 1
            )

    def delete(self, *args, **kwargs):
        question_id = self.question_id
        super().delete(*args, **kwargs)
        Question.objects.filter(pk=question_id).update(
            answers_count=F('answers_count') - 1
        )

    def recalculate_rating(self):
        total = self.likes.aggregate(total=Coalesce(Sum('value'), Value(0)))['total']
        Answer.objects.filter(pk=self.pk).update(rating=total)
        self.rating = total
        return total

    def get_page_number(self, per_page=None):
        """На какой странице списка ответов окажется этот ответ."""
        per_page = per_page or self.PAGE_SIZE
        ordered_ids = list(
            Answer.objects
            .filter(question_id=self.question_id)
            .order_by(*self._meta.ordering)
            .values_list('pk', flat=True)
        )
        try:
            position = ordered_ids.index(self.pk) + 1
        except ValueError:
            position = 1
        return math.ceil(position / per_page)

    def get_absolute_url(self):
        """Ссылка на страницу ответов с якорем на этот ответ (ТЗ 5)."""
        page = self.get_page_number()
        return f'{self.question.get_absolute_url()}?page={page}#answer-{self.pk}'


# ---------------------------------------------------------------------------
# Лайки
# ---------------------------------------------------------------------------

class QuestionLikeManager(models.Manager):
    def votes_of(self, user, questions):
        """Голоса пользователя за переданные вопросы: {question_id: ±1}.

        Один запрос на страницу — чтобы показать уже поставленные оценки
        и не получить N+1 на каждой карточке.
        """
        if not getattr(user, 'is_authenticated', False):
            return {}
        ids = [question.pk for question in questions]
        return dict(
            self.filter(user=user, question_id__in=ids)
            .values_list('question_id', 'value')
        )


class AnswerLikeManager(models.Manager):
    def votes_of(self, user, answers):
        """Голоса пользователя за переданные ответы: {answer_id: ±1}."""
        if not getattr(user, 'is_authenticated', False):
            return {}
        ids = [answer.pk for answer in answers]
        return dict(
            self.filter(user=user, answer_id__in=ids)
            .values_list('answer_id', 'value')
        )


class QuestionLike(models.Model):
    """Лайк/дизлайк вопроса.

    unique_together не даёт одному пользователю поставить две оценки
    одному вопросу — ограничение на уровне БД (ТЗ 3.1).
    """

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='question_likes',
        verbose_name='пользователь',
    )
    question = models.ForeignKey(
        Question,
        on_delete=models.CASCADE,
        related_name='likes',
        verbose_name='вопрос',
    )
    value = models.SmallIntegerField('оценка', default=1)
    created_at = models.DateTimeField('создан', default=timezone.now, db_index=True)

    objects = QuestionLikeManager()

    class Meta:
        verbose_name = 'лайк вопроса'
        verbose_name_plural = 'лайки вопросов'
        unique_together = (('user', 'question'),)

    def __str__(self):
        return f'{self.user} → вопрос {self.question_id}: {self.value:+d}'

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        self.question.recalculate_rating()

    def delete(self, *args, **kwargs):
        question = self.question
        super().delete(*args, **kwargs)
        question.recalculate_rating()


class AnswerLike(models.Model):
    """Лайк/дизлайк ответа.

    unique_together не даёт одному пользователю поставить две оценки
    одному ответу — ограничение на уровне БД (ТЗ 3.1).
    """

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='answer_likes',
        verbose_name='пользователь',
    )
    answer = models.ForeignKey(
        Answer,
        on_delete=models.CASCADE,
        related_name='likes',
        verbose_name='ответ',
    )
    value = models.SmallIntegerField('оценка', default=1)
    created_at = models.DateTimeField('создан', default=timezone.now, db_index=True)

    objects = AnswerLikeManager()

    class Meta:
        verbose_name = 'лайк ответа'
        verbose_name_plural = 'лайки ответов'
        unique_together = (('user', 'answer'),)

    def __str__(self):
        return f'{self.user} → ответ {self.answer_id}: {self.value:+d}'

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        self.answer.recalculate_rating()

    def delete(self, *args, **kwargs):
        answer = self.answer
        super().delete(*args, **kwargs)
        answer.recalculate_rating()
