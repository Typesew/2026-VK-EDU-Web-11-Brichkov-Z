# AskMe — вопросы и ответы

Учебный проект курса VK Education: клон Stack Overflow (вопросы, ответы,
теги, лайки, пользователи).

## ДЗ 3 — модели, админка, наполнение базы

Сайт отображает данные из PostgreSQL (read-only версия).

Схема данных (`db-schema/schema.png`):

```
User 1—1 Profile (аватар, о себе)
User 1—N Question N—M Tag
User 1—N Answer  N—1 Question
User 1—N QuestionLike / AnswerLike (unique_together против накрутки)
```

- Модели: `Profile`, `Tag`, `Question`, `Answer`, `QuestionLike`, `AnswerLike`
  (`web-edu/questions/models.py`);
- менеджер `QuestionManager` с типовыми выборками `new()`, `hot()`, `by_tag()`
  + `select_related`/`prefetch_related` против N+1;
- денормализованные счётчики `rating` и `answers_count`;
- админка `/admin/` на русском: list_display/поиск/фильтры, inline профиля
  у пользователя и ответов у вопроса, автодополнение полей, без N+1;
- наполнение базы: `python manage.py fill_db [ratio]` — при ratio=10000
  создаётся 10 000 пользователей, 100 000 вопросов, 1 000 000 ответов,
  2 000 000 лайков (Faker, `bulk_create` пачками, без `.save()` в циклах);
- 404 для несуществующих объектов, состояния пустоты на страницах.

## Запуск

Параметры подключения — в переменных окружения (`.env.docker` для Docker,
`.env.local` локально; в репозитории лежит пример `.env.example`).

```bash
cp .env.example .env.docker
docker compose up --build
docker compose exec app python manage.py fill_db 100
docker compose exec app python manage.py createsuperuser
```

Адрес в Docker: `http://localhost:8001`, админка — `/admin/`.
