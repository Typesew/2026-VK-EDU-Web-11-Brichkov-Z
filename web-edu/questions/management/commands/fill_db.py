"""Наполнение базы тестовыми данными (ТЗ 5).

Использование:

    python manage.py fill_db 10000        # полный объём из ТЗ
    python manage.py fill_db 10           # быстрая проверка
    python manage.py fill_db 100 --flush  # предварительно очистить базу

Пропорции (ratio = N):

    пользователей ............ N
    тегов .................... N
    вопросов ................. N * 10
    ответов .................. N * 100
    лайков (вопросы+ответы) .. N * 200

Производительность:
  * никаких .save() в цикле — только bulk_create пачками;
  * тексты берутся из заранее сгенерированных Faker-пулов, а не
    генерируются на каждый объект (иначе 1 000 000 ответов считались бы
    несколько минут);
  * пароль хешируется один раз и переиспользуется;
  * (пользователь, вопрос) и (пользователь, ответ) не повторяются,
    поэтому unique_together не нарушается.
"""

import random
import time
from array import array
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.contrib.auth.hashers import make_password
from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction
from django.db.models import OuterRef, Subquery, Sum, Value
from django.db.models.functions import Coalesce
from django.utils import timezone
from faker import Faker

from questions.models import (
    Answer,
    AnswerLike,
    Profile,
    Question,
    QuestionLike,
    Tag,
)

User = get_user_model()

# сколько объектов отправляем в БД за один bulk_create
CHUNK_SIZE = 2000

# пароль всех тестовых пользователей
TEST_PASSWORD = 'password123'

# доля лайков, которые приходятся на вопросы (остальное — на ответы)
QUESTION_LIKES_SHARE = 0.6

# вероятность положительной оценки
POSITIVE_LIKE_SHARE = 0.85


def chunks(iterable, size=CHUNK_SIZE):
    """Режет поток объектов на пачки для bulk_create."""
    batch = []
    for item in iterable:
        batch.append(item)
        if len(batch) >= size:
            yield batch
            batch = []
    if batch:
        yield batch


class Command(BaseCommand):
    help = 'Наполняет базу тестовыми данными: python manage.py fill_db [ratio]'

    def add_arguments(self, parser):
        parser.add_argument(
            'ratio',
            nargs='?',
            type=int,
            default=10,
            help='коэффициент заполнения (по умолчанию 10)',
        )
        parser.add_argument(
            '--flush',
            action='store_true',
            help='предварительно очистить таблицы приложения',
        )

    def handle(self, *args, **options):
        ratio = options['ratio']
        if ratio < 1:
            raise CommandError('ratio должен быть положительным целым числом')

        counts = {
            'users': ratio,
            'tags': ratio,
            'questions': ratio * 10,
            'answers': ratio * 100,
            'question_likes': int(ratio * 200 * QUESTION_LIKES_SHARE),
        }
        counts['answer_likes'] = ratio * 200 - counts['question_likes']

        self.fake = Faker('ru_RU')
        Faker.seed(0)
        random.seed(0)

        started = time.monotonic()

        if options['flush']:
            self.stdout.write('Очищаю таблицы приложения...')
            self._flush()

        with transaction.atomic():
            self.stdout.write(f'Генерирую данные (ratio={ratio})...')

            user_ids = self._create_users(counts['users'])
            self._create_profiles(user_ids)
            self.stdout.write(f'  пользователи: {len(user_ids)}')

            tag_ids = self._create_tags(counts['tags'])
            self.stdout.write(f'  теги: {len(tag_ids)}')

            answers_per_question = self._random_distribution(
                counts['answers'], counts['questions']
            )
            question_ids = self._create_questions(
                counts['questions'], user_ids, answers_per_question
            )
            self.stdout.write(f'  вопросы: {len(question_ids)}')

            self._create_question_tags(question_ids, tag_ids)

            answer_ids = self._create_answers(
                question_ids, user_ids, answers_per_question, counts['answers']
            )
            self.stdout.write(f'  ответы: {len(answer_ids)}')

            question_likes = self._create_question_likes(
                question_ids, user_ids, counts['question_likes']
            )
            answer_likes = self._create_answer_likes(
                answer_ids, user_ids, counts['answer_likes']
            )
            self.stdout.write(
                f'  лайки: {question_likes} на вопросы + {answer_likes} на ответы'
            )

            self._recalculate_ratings()

        elapsed = time.monotonic() - started
        planned_likes = counts['question_likes'] + counts['answer_likes']
        actual_likes = question_likes + answer_likes
        if actual_likes < planned_likes:
            self.stdout.write(self.style.WARNING(
                f'Лайков создано {actual_likes} вместо {planned_likes}: '
                f'при малом ratio не хватает уникальных пар (пользователь, сущность). '
                f'Начиная с ratio=100 объём выдерживается полностью.'
            ))
        self.stdout.write(self.style.SUCCESS(
            f'Готово за {elapsed:.1f} с. '
            f'Пользователей: {counts["users"]}, '
            f'вопросов: {counts["questions"]}, '
            f'ответов: {counts["answers"]}, '
            f'лайков: {actual_likes}'
        ))

    # ------------------------------------------------------------------
    # Очистка
    # ------------------------------------------------------------------

    def _flush(self):
        """Быстрая очистка доменных таблиц.

        Обычный queryset.delete() для миллиона ответов работает минутами,
        поэтому здесь используется TRUNCATE: он очищает таблицы целиком
        одним запросом. Суперпользователи сохраняются.
        """
        tables = [
            AnswerLike._meta.db_table,
            QuestionLike._meta.db_table,
            Answer._meta.db_table,
            Question._meta.db_table,
            Tag._meta.db_table,
            Profile._meta.db_table,
        ]
        with connection.cursor() as cursor:
            cursor.execute(
                'TRUNCATE TABLE {} RESTART IDENTITY CASCADE'.format(
                    ', '.join(f'"{table}"' for table in tables)
                )
            )
            cursor.execute(
                'DELETE FROM "{}" WHERE is_superuser = false'.format(
                    User._meta.db_table
                )
            )

    # ------------------------------------------------------------------
    # Пользователи и профили
    # ------------------------------------------------------------------

    def _create_users(self, count):
        """Создаёт пользователей и возвращает список их id.

        Пароль хешируется один раз (make_password) и переиспользуется:
        честное хеширование 10 000 паролей заняло бы десятки минут.
        """
        fake = self.fake
        password_hash = make_password(TEST_PASSWORD)

        def generate():
            for index in range(count):
                yield User(
                    username=f'{fake.user_name()}_{index}',
                    email=fake.email(),
                    password=password_hash,
                    is_active=True,
                )

        user_ids = array('q')
        for batch in chunks(generate()):
            User.objects.bulk_create(batch, batch_size=CHUNK_SIZE)
            user_ids.extend(user.pk for user in batch)
        return user_ids

    def _create_profiles(self, user_ids):
        profiles = (Profile(user_id=user_id) for user_id in user_ids)
        for batch in chunks(profiles):
            Profile.objects.bulk_create(batch, batch_size=CHUNK_SIZE)

    # ------------------------------------------------------------------
    # Теги
    # ------------------------------------------------------------------

    def _create_tags(self, count):
        fake = self.fake
        names = set()
        while len(names) < count:
            names.add(f'{fake.word()}-{fake.word()}')

        now = timezone.now()
        tag_ids = array('q')
        batch = []
        for index, name in enumerate(sorted(names)):
            batch.append(Tag(name=name, created_at=now - timedelta(minutes=index)))
            if len(batch) >= CHUNK_SIZE:
                Tag.objects.bulk_create(batch, batch_size=CHUNK_SIZE)
                tag_ids.extend(tag.pk for tag in batch)
                batch = []
        if batch:
            Tag.objects.bulk_create(batch, batch_size=CHUNK_SIZE)
            tag_ids.extend(tag.pk for tag in batch)
        return tag_ids

    # ------------------------------------------------------------------
    # Вопросы
    # ------------------------------------------------------------------

    @staticmethod
    def _random_distribution(total, buckets):
        """Раскидывает total «шаров» по buckets «корзинам» случайно.

        Получается естественный разброс: у части вопросов ноль ответов,
        у большинства — около среднего, у редких — заметно больше.
        Иначе у всех вопросов было бы ровно одинаковое число ответов.
        """
        counts = [0] * buckets
        for _ in range(total):
            counts[random.randrange(buckets)] += 1
        return counts

    @staticmethod
    def _weighted_counts(total, buckets, max_per_bucket):
        """Распределяет total лайков по вопросам с сильным перекосом.

        Большинство вопросов получает мало оценок, единицы — много:
        так «лучшие вопросы» действительно отличаются друг от друга,
        а не идут с одинаковым рейтингом.

        Возвращает список длиной buckets; сумма может быть меньше total,
        если мест физически не хватает (buckets * max_per_bucket < total).
        """
        capacity = buckets * max_per_bucket
        total = min(total, capacity)

        weights = [random.random() ** 3 for _ in range(buckets)]
        weight_sum = sum(weights) or 1.0
        raw = [total * weight / weight_sum for weight in weights]
        counts = [min(max_per_bucket, int(value)) for value in raw]

        # добираем остаток, потерянный при округлении: раздаём по одной
        # оценки, начиная с тех, у кого больше дробная часть. Цикл конечен:
        # как только свободных мест не осталось — выходим.
        remainder = total - sum(counts)
        if remainder > 0:
            order = sorted(range(buckets), key=lambda i: raw[i] % 1, reverse=True)
            while remainder > 0:
                progressed = False
                for index in order:
                    if remainder <= 0:
                        break
                    if counts[index] < max_per_bucket:
                        counts[index] += 1
                        remainder -= 1
                        progressed = True
                if not progressed:
                    break
        return counts

    def _create_questions(self, count, user_ids, answers_per_question):
        fake = self.fake
        title_pool = [fake.sentence(nb_words=8)[:200] for _ in range(1000)]
        text_pool = [fake.paragraph(nb_sentences=5) for _ in range(1000)]

        now = timezone.now()

        def generate():
            for index in range(count):
                yield Question(
                    title=random.choice(title_pool),
                    text=random.choice(text_pool),
                    author_id=random.choice(user_ids),
                    answers_count=answers_per_question[index],
                    rating=0,
                    is_active=True,
                    # даты разные, иначе сортировка «новые сверху» и
                    # пагинация теряли бы стабильность
                    created_at=now - timedelta(minutes=count - index),
                )

        question_ids = array('q')
        for batch in chunks(generate()):
            Question.objects.bulk_create(batch, batch_size=CHUNK_SIZE)
            question_ids.extend(question.pk for question in batch)
        return question_ids

    def _create_question_tags(self, question_ids, tag_ids, min_tags=1, max_tags=3):
        through = Question.tags.through
        tag_list = list(tag_ids)

        def generate():
            for question_id in question_ids:
                for tag_id in random.sample(tag_list, random.randint(min_tags, max_tags)):
                    yield through(question_id=question_id, tag_id=tag_id)

        for batch in chunks(generate()):
            through.objects.bulk_create(batch, batch_size=CHUNK_SIZE)

    # ------------------------------------------------------------------
    # Ответы
    # ------------------------------------------------------------------

    def _create_answers(self, question_ids, user_ids, answers_per_question, count):
        fake = self.fake
        answer_pool = [fake.paragraph(nb_sentences=3) for _ in range(1000)]
        now = timezone.now()

        def generate():
            created = 0
            for index, question_id in enumerate(question_ids):
                for _ in range(answers_per_question[index]):
                    yield Answer(
                        question_id=question_id,
                        author_id=random.choice(user_ids),
                        text=random.choice(answer_pool),
                        is_correct=False,
                        rating=0,
                        created_at=now - timedelta(minutes=count - created),
                    )
                    created += 1

        answer_ids = array('q')
        for batch in chunks(generate()):
            Answer.objects.bulk_create(batch, batch_size=CHUNK_SIZE)
            answer_ids.extend(answer.pk for answer in batch)

        # у части вопросов отмечаем один правильный ответ
        self._mark_correct_answers(question_ids)
        return answer_ids

    @staticmethod
    def _mark_correct_answers(question_ids):
        """У ~20% вопросов отмечает один правильный ответ.

        Делается двумя запросами, а не по запросу на вопрос:
        иначе на 100 000 вопросов получилось бы 20 000 лишних обращений к БД.
        """
        sample = random.sample(list(question_ids), max(1, len(question_ids) // 5))

        first_answer = {}
        rows = (
            Answer.objects
            .filter(question_id__in=sample)
            .values_list('question_id', 'pk')
            .order_by('pk')
        )
        for question_id, answer_id in rows:
            first_answer.setdefault(question_id, answer_id)

        Answer.objects.filter(pk__in=list(first_answer.values())).update(is_correct=True)

    # ------------------------------------------------------------------
    # Лайки
    # ------------------------------------------------------------------

    def _create_question_likes(self, question_ids, user_ids, count):
        """Лайки вопросов.

        Для каждого вопроса выбираем неповторяющихся пользователей через
        random.sample — так пара (user, question) гарантированно уникальна
        и unique_together не нарушается.
        """
        user_list = list(user_ids)
        questions_count = len(question_ids)
        max_per_question = len(user_list)
        per_question = self._weighted_counts(count, questions_count, max_per_question)

        skipped = 0

        def generate():
            nonlocal skipped
            for index, question_id in enumerate(question_ids):
                amount = min(per_question[index], max_per_question)
                skipped += per_question[index] - amount
                users = random.sample(user_list, amount) if amount else ()
                for user_id in users:
                    yield QuestionLike(
                        user_id=user_id,
                        question_id=question_id,
                        value=self._like_value(),
                    )

        created = 0
        for batch in chunks(generate()):
            QuestionLike.objects.bulk_create(batch, batch_size=CHUNK_SIZE)
            created += len(batch)

        if skipped:
            self.stdout.write(self.style.WARNING(
                f'  пропущено {skipped} лайков вопросов: пользователей меньше, '
                f'чем требуется по формуле (при ratio>=100 такого не бывает)'
            ))
        return created

    def _create_answer_likes(self, answer_ids, user_ids, count):
        """Лайки ответов: на часть ответов по одному лайку.

        Один лайк на ответ — значит пара (user, answer) уникальна.
        """
        if count <= 0:
            return 0

        step = len(answer_ids) / count
        next_at = 0.0

        def generate():
            nonlocal next_at
            if not count:
                return
            for index, answer_id in enumerate(answer_ids):
                if index >= next_at:
                    yield AnswerLike(
                        user_id=random.choice(user_ids),
                        answer_id=answer_id,
                        value=self._like_value(),
                    )
                    next_at += step

        created = 0
        for batch in chunks(generate()):
            AnswerLike.objects.bulk_create(batch, batch_size=CHUNK_SIZE)
            created += len(batch)
        return created

    @staticmethod
    def _like_value():
        return 1 if random.random() < POSITIVE_LIKE_SHARE else -1

    # ------------------------------------------------------------------
    # Денормализованные рейтинги
    # ------------------------------------------------------------------

    @staticmethod
    def _recalculate_ratings():
        """Считает рейтинги одним UPDATE на таблицу (без запроса на строку)."""
        question_totals = (
            QuestionLike.objects
            .filter(question_id=OuterRef('pk'))
            .values('question_id')
            .annotate(total=Sum('value'))
            .values('total')
        )
        Question.objects.update(rating=Coalesce(Subquery(question_totals), Value(0)))

        answer_totals = (
            AnswerLike.objects
            .filter(answer_id=OuterRef('pk'))
            .values('answer_id')
            .annotate(total=Sum('value'))
            .values('total')
        )
        Answer.objects.update(rating=Coalesce(Subquery(answer_totals), Value(0)))
