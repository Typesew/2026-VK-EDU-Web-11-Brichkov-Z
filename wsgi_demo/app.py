"""Простой WSGI-скрипт без Django (ТЗ 4 ДЗ6).

Запускается gunicorn-ом на порту 8081 и:
  * выводит список переданных GET- и POST-параметров;
  * по пути /bench.html отдаёт статический документ — он нужен для
    нагрузочного теста «статика через gunicorn» (ДЗ6, п. 7).

Запуск (приложение берётся из конфига wsgi_demo.conf.py):
    gunicorn -c gunicorn/wsgi_demo.conf.py
"""

import os
from html import escape
from urllib.parse import parse_qs

# откуда отдавать статический документ для нагрузочного теста
STATIC_DIR = os.environ.get('WSGI_STATIC_DIR', '/srv/askme/static')
BENCH_FILE = 'bench.html'

PAGE_TEMPLATE = """<!DOCTYPE html>
<html lang="ru">
<head>
    <meta charset="utf-8">
    <title>WSGI-демо</title>
    <style>
        body {{ font-family: system-ui, sans-serif; margin: 40px; color: #232629; }}
        h1 {{ font-size: 22px; }}
        table {{ border-collapse: collapse; margin: 12px 0 24px; }}
        th, td {{ border: 1px solid #d6d9dc; padding: 6px 12px; text-align: left; }}
        th {{ background: #f1f2f3; }}
        code {{ background: #f1f2f3; padding: 2px 6px; border-radius: 4px; }}
        .empty {{ color: #6a737c; }}
    </style>
</head>
<body>
    <h1>Простой WSGI-скрипт</h1>
    <p>Приложение без Django, запущено gunicorn-ом на порту 8081.</p>
    <p>Метод запроса: <code>{method}</code>, путь: <code>{path}</code></p>

    <h2>GET-параметры</h2>
    {get_table}

    <h2>POST-параметры</h2>
    {post_table}
</body>
</html>
"""

EMPTY_ROW = '<p class="empty">— параметров нет —</p>'


def _params_table(params):
    if not params:
        return EMPTY_ROW

    rows = []
    for name, values in params.items():
        for value in values:
            rows.append(
                f'<tr><td>{escape(name)}</td><td>{escape(value)}</td></tr>'
            )
    return (
        '<table><tr><th>параметр</th><th>значение</th></tr>'
        + ''.join(rows)
        + '</table>'
    )


def _read_post_body(environ):
    """Читает тело POST-запроса (application/x-www-form-urlencoded)."""
    try:
        length = int(environ.get('CONTENT_LENGTH') or 0)
    except (TypeError, ValueError):
        length = 0
    if length <= 0:
        return ''
    return environ['wsgi.input'].read(length).decode('utf-8', 'replace')


def _serve_bench_file(start_response):
    """Отдаёт статический документ для нагрузочного теста."""
    path = os.path.join(STATIC_DIR, BENCH_FILE)
    try:
        with open(path, 'rb') as handle:
            body = handle.read()
    except OSError:
        start_response('404 Not Found', [('Content-Type', 'text/plain; charset=utf-8')])
        return [b'bench.html not found']

    start_response('200 OK', [
        ('Content-Type', 'text/html; charset=utf-8'),
        ('Content-Length', str(len(body))),
    ])
    return [body]


def application(environ, start_response):
    """Точка входа WSGI."""
    path = environ.get('PATH_INFO', '/')
    method = environ.get('REQUEST_METHOD', 'GET')

    # тот же документ, что nginx отдаёт как статику
    if path.endswith(BENCH_FILE):
        return _serve_bench_file(start_response)

    get_params = parse_qs(environ.get('QUERY_STRING', ''), keep_blank_values=True)
    post_params = parse_qs(_read_post_body(environ), keep_blank_values=True)

    body = PAGE_TEMPLATE.format(
        method=escape(method),
        path=escape(path),
        get_table=_params_table(get_params),
        post_table=_params_table(post_params),
    ).encode('utf-8')

    start_response('200 OK', [
        ('Content-Type', 'text/html; charset=utf-8'),
        ('Content-Length', str(len(body))),
    ])
    return [body]
