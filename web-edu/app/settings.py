"""
Настройки проекта AskMe (ДЗ3).

Конфигурация читается из переменных окружения (файлы .env):

    hw_2/.env.local    — локальный запуск (venv + runserver)
    hw_2/.env.docker   — запуск через docker compose
    hw_2/.env.example  — шаблон с перечнем переменных, лежит в репозитории

Какой файл читать, можно переопределить переменной DJANGO_ENV_FILE.
"""

import os
from pathlib import Path

from celery.schedules import crontab
from dotenv import load_dotenv

# hw_2/web-edu
BASE_DIR = Path(__file__).resolve().parent.parent
# hw_2
ENV_DIR = BASE_DIR.parent

ENV_FILE = Path(os.environ.get('DJANGO_ENV_FILE', ENV_DIR / '.env.local'))
load_dotenv(ENV_FILE)


def env_bool(name, default=False):
    """Переменная окружения → True/False."""
    return os.environ.get(name, str(default)).strip().lower() in ('1', 'true', 'yes', 'on')


def env_list(name, default=''):
    return [item.strip() for item in os.environ.get(name, default).split(',') if item.strip()]


# ---------------------------------------------------------------------------
# Безопасность
# ---------------------------------------------------------------------------

SECRET_KEY = os.environ.get('SECRET_KEY', 'django-insecure-change-me-in-env')

DEBUG = env_bool('DEBUG', True)

ALLOWED_HOSTS = env_list('ALLOWED_HOSTS', '*')


# ---------------------------------------------------------------------------
# Приложения и middleware
# ---------------------------------------------------------------------------

INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    # нужен для полнотекстового поиска и GIN-индексов в PostgreSQL
    'django.contrib.postgres',
    'questions.apps.QuestionsConfig',
    'core.apps.CoreConfig',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]


def show_toolbar(request):
    """django-debug-toolbar работает только при DEBUG=True (ТЗ 6)."""
    return bool(DEBUG)


if DEBUG:
    # Тулбар подключается только в режиме разработки: в боевом режиме
    # его нет ни в INSTALLED_APPS, ни в MIDDLEWARE, ни в urls.py.
    INSTALLED_APPS.append('debug_toolbar')
    MIDDLEWARE.insert(0, 'debug_toolbar.middleware.DebugToolbarMiddleware')

    # В Docker запрос приходит не с 127.0.0.1, поэтому показ тулбара
    # завязан не на INTERNAL_IPS, а на функцию show_toolbar выше.
    INTERNAL_IPS = ['127.0.0.1']

    DEBUG_TOOLBAR_CONFIG = {
        'SHOW_TOOLBAR_CALLBACK': 'app.settings.show_toolbar',
    }

ROOT_URLCONF = 'app.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [BASE_DIR / 'questions' / 'templates'],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
                # данные для правой колонки: популярные теги и лучшие пользователи
                'questions.context_processors.sidebar',
                # адрес websocket centrifugo для real-time
                'questions.context_processors.frontend',
            ],
        },
    },
]

WSGI_APPLICATION = 'app.wsgi.application'


# ---------------------------------------------------------------------------
# База данных: PostgreSQL (ТЗ 7.1)
# ---------------------------------------------------------------------------

DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.postgresql',
        'NAME': os.environ.get('POSTGRES_DB', 'askme'),
        'USER': os.environ.get('POSTGRES_USER', 'askme'),
        'PASSWORD': os.environ.get('POSTGRES_PASSWORD', 'askme'),
        'HOST': os.environ.get('POSTGRES_HOST', '127.0.0.1'),
        'PORT': os.environ.get('POSTGRES_PORT', '5432'),
        'CONN_MAX_AGE': 60,
    }
}




# ---------------------------------------------------------------------------
# Redis: кеш, брокер celery и расписание beat (ТЗ 3)
# ---------------------------------------------------------------------------
# Для кеша, брокера сообщений и расписания celerybeat используются РАЗНЫЕ
# базы redis — иначе ключи разных подсистем перемешиваются.

REDIS_HOST = os.environ.get('REDIS_HOST', '127.0.0.1')
REDIS_PORT = os.environ.get('REDIS_PORT', '6379')
REDIS_CACHE_DB = os.environ.get('REDIS_CACHE_DB', '0')
REDIS_BROKER_DB = os.environ.get('REDIS_BROKER_DB', '1')
REDIS_BEAT_DB = os.environ.get('REDIS_BEAT_DB', '2')

CACHES = {
    'default': {
        'BACKEND': 'django_redis.cache.RedisCache',
        'LOCATION': f'redis://{REDIS_HOST}:{REDIS_PORT}/{REDIS_CACHE_DB}',
        'OPTIONS': {'CLIENT_CLASS': 'django_redis.client.DefaultClient'},
        'TIMEOUT': 60 * 10,
    }
}


# ---------------------------------------------------------------------------
# Celery + celerybeat (ТЗ 3)
# ---------------------------------------------------------------------------

CELERY_BROKER_URL = f'redis://{REDIS_HOST}:{REDIS_PORT}/{REDIS_BROKER_DB}'
CELERY_RESULT_BACKEND = f'redis://{REDIS_HOST}:{REDIS_PORT}/{REDIS_BEAT_DB}'
CELERY_ACCEPT_CONTENT = ['json']
CELERY_TASK_SERIALIZER = 'json'
CELERY_RESULT_SERIALIZER = 'json'
CELERY_TIMEZONE = 'Europe/Moscow'

# расписание периодических задач хранится в redis
CELERY_BEAT_SCHEDULER = 'redbeat.RedBeatScheduler'
CELERY_REDBEAT_REDIS_URL = f'redis://{REDIS_HOST}:{REDIS_PORT}/{REDIS_BEAT_DB}'
CELERY_REDBEAT_LOCK_TIMEOUT = 60 * 5

# как часто пересчитывать кеши правой колонки (ТЗ 4)
CELERY_BEAT_SCHEDULE = {
    'recalculate-popular-tags': {
        'task': 'questions.tasks.recalculate_popular_tags',
        'schedule': crontab(minute='*/10'),
    },
    'recalculate-best-members': {
        'task': 'questions.tasks.recalculate_best_members',
        'schedule': crontab(minute='*/15'),
    },
}


# ---------------------------------------------------------------------------
# Centrifugo: real-time сообщения о новых ответах (ТЗ 5)
# ---------------------------------------------------------------------------

CENTRIFUGO_API_URL = os.environ.get('CENTRIFUGO_API_URL', 'http://127.0.0.1:8002/api')
CENTRIFUGO_WS_URL = os.environ.get('CENTRIFUGO_WS_URL', 'ws://127.0.0.1:8002/connection/websocket')
CENTRIFUGO_API_KEY = os.environ.get('CENTRIFUGO_API_KEY', 'askme-api-key')
CENTRIFUGO_TOKEN_SECRET = os.environ.get('CENTRIFUGO_TOKEN_SECRET', 'askme-token-secret')
CENTRIFUGO_CHANNEL_PREFIX = os.environ.get('CENTRIFUGO_CHANNEL_PREFIX', 'questions')
# сколько живёт connection-токен, секунд
CENTRIFUGO_TOKEN_TTL = 60 * 60


# ---------------------------------------------------------------------------
# Email (ТЗ 6)
# ---------------------------------------------------------------------------

# В Django 6 настройки EMAIL_* заменены словарём MAILERS, задавать их
# одновременно нельзя. Параметры SMTP берём из .env.
MAILERS = {
    'default': {
        'BACKEND': 'django.core.mail.backends.smtp.EmailBackend',
        'OPTIONS': {
            'host': os.environ.get('EMAIL_HOST', '127.0.0.1'),
            'port': int(os.environ.get('EMAIL_PORT', '1025')),
            'username': os.environ.get('EMAIL_HOST_USER', ''),
            'password': os.environ.get('EMAIL_HOST_PASSWORD', ''),
            'use_tls': env_bool('EMAIL_USE_TLS', False),
            'timeout': 10,
        },
    },
}

DEFAULT_FROM_EMAIL = os.environ.get('DEFAULT_FROM_EMAIL', 'askme@example.com')


# ---------------------------------------------------------------------------
# Аутентификация
# ---------------------------------------------------------------------------

# куда Django отправляет неавторизованного пользователя
LOGIN_URL = 'login'
LOGIN_REDIRECT_URL = 'index'
LOGOUT_REDIRECT_URL = 'index'

# ошибку CSRF на AJAX-адресах отдаём JSON-ом (см. questions/api.py)
CSRF_FAILURE_VIEW = 'questions.api.csrf_failure'

AUTH_PASSWORD_VALIDATORS = [
    {
        'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator',
    },
]


# ---------------------------------------------------------------------------
# Локализация (ТЗ 3.2: админка на русском)
# ---------------------------------------------------------------------------

LANGUAGE_CODE = 'ru-ru'

TIME_ZONE = 'Europe/Moscow'

USE_I18N = True

USE_TZ = True


# ---------------------------------------------------------------------------
# Файлы: статика и media
# ---------------------------------------------------------------------------

STATIC_URL = 'static/'

# куда collectstatic собирает статику.
# В ДЗ6 эту директорию отдаёт nginx (ask_pupkin/static), поэтому она лежит
# рядом с проектом, а не внутри web-edu.
STATIC_ROOT = BASE_DIR.parent / 'static'

# Исходная статика приложения questions/static/ находится автоматически
# (app directories finder), отдельный STATICFILES_DIRS не нужен.

MEDIA_URL = 'media/'

MEDIA_ROOT = BASE_DIR / 'media'


# ---------------------------------------------------------------------------
# Прочее
# ---------------------------------------------------------------------------

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'


