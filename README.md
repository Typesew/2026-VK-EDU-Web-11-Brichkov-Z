# AskMe — вопросы и ответы

Учебный проект курса VK Education: клон Stack Overflow (вопросы, ответы,
теги, лайки, пользователи).

## ДЗ 2 — Django: view, URL, шаблоны, пагинация

Вёрстка перенесена в шаблоны Django, данные пока — заглушки в
`web-edu/questions/data.py` (в следующем ДЗ заменяются базой данных).

```
web-edu/
├── manage.py
├── app/            — настройки проекта (settings.py, urls.py, wsgi.py)
└── questions/      — приложение «вопросы»
    ├── urls.py     — именованные маршруты
    ├── views.py    — вьюхи + общая функция пагинации paginate()
    ├── data.py     — данные-заглушки
    └── templates/questions/ — base.html, партиалы (extends/include)
```

Маршруты: `/` (новые), `/hot/` (популярные), `/tag/<тег>/`, `/question/<id>/`,
`/ask/`, `/login/`, `/signup/`, `/profile/`. В шаблонах нет хардкода:
ссылки — тегом `{% url %}`, статика — `{% static %}`.

Пагинация: `paginate(objects_list, request, per_page)` — общая функция,
некорректные `?page=` (abc, 0, 999999) приводятся к первой странице,
пагинатор рисует «окно» вокруг текущей (`get_elided_page_range`).

## Запуск

Локально:

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cd web-edu && python manage.py runserver
```

В Docker:

```bash
docker compose up --build        # http://localhost:8001
```
