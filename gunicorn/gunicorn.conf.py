"""Конфигурация gunicorn для Django-приложения AskMe (ТЗ 3 ДЗ6).

Конфигурационный файл сам запускает приложение проекта (аналог
askme_pupkin.wsgi из ТЗ) с двумя процессами-воркерами:

    gunicorn -c gunicorn/gunicorn.conf.py
"""

import os

# каталог Django-проекта (web-edu) вычисляется от расположения этого файла,
# поэтому запуск работает и внутри docker, и локально
chdir = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'web-edu'
)

bind = '0.0.0.0:8080'            # порт, на который проксирует nginx
workers = 2                      # ровно два процесса-воркера, как требует ТЗ
worker_class = 'sync'
wsgi_app = 'app.wsgi:application'  # приложение проекта (аналог askme_pupkin.wsgi)

timeout = 60
graceful_timeout = 30
keepalive = 5

accesslog = '-'
errorlog = '-'
loglevel = 'info'
