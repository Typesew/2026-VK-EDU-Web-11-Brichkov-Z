"""Конфигурация gunicorn для простого WSGI-скрипта (ТЗ 4 ДЗ6).

Запуск:
    gunicorn -c gunicorn/wsgi_demo.conf.py
"""

import os

# корень hw_6 — вычисляется от расположения этого файла,
# поэтому запуск работает и внутри docker, и локально
chdir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

bind = '0.0.0.0:8081'        # по ТЗ скрипт доступен на localhost:8081
workers = 2
worker_class = 'sync'
wsgi_app = 'wsgi_demo.app:application'   # простой WSGI-скрипт без Django

accesslog = '-'
errorlog = '-'
loglevel = 'info'
