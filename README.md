# AskMe — вопросы и ответы

Учебный проект курса VK Education: клон Stack Overflow (вопросы, ответы,
теги, лайки, пользователи).

## ДЗ 5 — Redis, Celery, Centrifugo, email, полнотекстовый поиск

- **Redis** в трёх ролях (разные номера БД): кэш Django, брокер Celery,
  хранилище расписания redbeat;
- **Celery**: фоновые задачи в `web-edu/questions/tasks.py` — пересчёт
  популярных тегов и лучших пользователей для правой колонки (кеш, fallback
  в БД при промахе), публикация нового ответа в Centrifugo, письмо автору
  вопроса; периодичность — `CELERY_BEAT_SCHEDULE` (celerybeat + redbeat);
- **Centrifugo** (`centrifugo/config.json`, порт 8002): при добавлении ответа
  все, кто открыл страницу вопроса, видят его без перезагрузки
  (первая страница — вставка карточки, другие — alert); подключение по
  JWT connection-токену, публикация через HTTP API из celery-таски;
- **Email**: уведомление автору вопроса о новом ответе; SMTP — MailDev
  (веб-интерфейс на `http://localhost:1080`);
- **Полнотекстовый поиск** PostgreSQL: GIN-индекс по `SearchVector(title,
  text, config='russian')`, ранжирование `SearchRank`, страница `/search/`,
  выпадающие подсказки `/ajax/search/` с debounce 300 мс.

## Запуск

```bash
cp .env.example .env.docker
docker compose up --build
docker compose exec app python manage.py fill_db 100
```

Сервисы: `db`, `redis`, `app` (:8000), `celery`, `celerybeat`, `centrifugo`
(:8002), `maildev` (:1080). Главная — `http://localhost/`.
