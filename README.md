# AskMe — вопросы и ответы

Учебный проект курса VK Education: клон Stack Overflow (вопросы, ответы,
теги, лайки, пользователи).

## ДЗ 6 — веб-серверы: gunicorn + nginx + нагрузочное тестирование

Проект работает в production-схеме: **nginx** впереди, Django за **gunicorn**,
плюс простой WSGI-скрипт без Django и замеры ApacheBench.

```
nginx  (:80)   — статика (gzip, кэш 30 дней), /uploads/, проксирование
                 динамики в gunicorn, proxy_cache (заголовок X-Proxy-Cache)
gunicorn (:8080) — Django, конфиг gunicorn/gunicorn.conf.py
                   (wsgi_app = 'app.wsgi:application', workers = 2)
gunicorn (:8081) — WSGI-демо без Django: таблицы GET/POST параметров
                   (wsgi_demo/app.py, конфиг gunicorn/wsgi_demo.conf.py)
db / redis / celery / celerybeat / centrifugo / maildev — инфраструктура
```

- `nginx/nginx.conf` — 44 строки: `/uploads/` приоритетнее правил статики
  (`location ^~`), файлы по расширению из `static/`, `expires` + gzip,
  `upstream askme_backend`, `proxy_cache` + `proxy_cache_bypass $arg_nocache`;
- `benchmarks/` — сырые выводы `ab -n 5000 -c 20` и сводка `results.md`:
  статика через nginx 5236.79 req/s против 1693.93 через gunicorn (в 3,1 раза
  быстрее); `proxy_cache` ускоряет динамику в 16,5 раза (5378.48 против
  325.65 req/s);
- `static/sample.html` открывается браузером по адресу `http://localhost/sample.html`.

## Запуск

```bash
cp .env.example .env.docker
docker compose up -d --build
docker compose exec app python manage.py fill_db 100
```

| Адрес | Что это |
|---|---|
| http://localhost/ | сайт через nginx (проксирование в gunicorn) |
| http://localhost/sample.html | статика из `static/` |
| http://localhost/uploads/sample.txt | файлы из `uploads/` |
| http://localhost:8080 | Django напрямую через gunicorn |
| http://localhost:8081 | простой WSGI-скрипт (GET/POST параметры) |
| http://localhost:1080 | MailDev (письма) |
| /admin/ | админка |

## Как развивался проект

ДЗ1 — статическая вёрстка (`public/`); ДЗ2 — Django (роутинг, шаблоны,
пагинация); ДЗ3 — модели, админка, PostgreSQL, `fill_db`; ДЗ4 — авторизация,
формы, аватарки, AJAX; ДЗ5 — Redis/Celery/Centrifugo/email/поиск; ДЗ6 —
gunicorn + nginx + бенчмарки.
