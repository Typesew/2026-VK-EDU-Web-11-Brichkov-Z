# AskMe — вопросы и ответы

Учебный проект курса VK Education: клон Stack Overflow (вопросы, ответы,
теги, лайки, пользователи).

## ДЗ 4 — авторизация, формы, аватарки, AJAX

Сайт стал интерактивным: пользователь может зарегистрироваться, войти,
задавать вопросы, отвечать и голосовать.

- Приложение `web-edu/core/`: `/login/` (с безопасной обработкой `?next=`),
  `/signup/` (валидация пароля через `AUTH_PASSWORD_VALIDATORS`, создание
  связанного Profile), `/logout/`, `/profile/` (email, ник, аватар);
- формы — наследники `forms.Form`/`ModelForm`: валидация в `clean()`,
  создание сущностей в `save()`, ошибки под полями, введённые данные
  сохраняются;
- аватарки: `ImageField` + `upload_to` с uuid-именами (пути неперебираемые),
  бэкенд-валидация (расширения, ≤ 2 МБ), файлы в `MEDIA_ROOT`;
- AJAX (JSON): лайк/дизлайк вопроса и ответа, отметка правильного ответа
  (только автор вопроса) — `/ajax/question/vote/`, `/ajax/answer/vote/`,
  `/ajax/answer/correct/`; проверки авторизации (401 + адрес логина), CSRF,
  обработка ошибок на клиенте;
- элементы для гостей задизейблены, серверные проверки дублируют клиентские.

## Запуск

```bash
cp .env.example .env.docker
docker compose up --build
docker compose exec app python manage.py fill_db 100
docker compose exec app python manage.py createsuperuser
```

Адрес в Docker: `http://localhost:8001`, админка — `/admin/`.
