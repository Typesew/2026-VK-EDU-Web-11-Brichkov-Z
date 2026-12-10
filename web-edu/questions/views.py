"""Вьюхи проекта AskMe.

Базы данных пока нет, поэтому все данные берутся из questions/data.py.
Когда дойдём до моделей, поменяются только источники данных —
структура вьюх останется такой же.
"""

import re

from django.core.paginator import Paginator
from django.http import Http404
from django.shortcuts import redirect, render

from .data import ANSWERS, BEST_MEMBERS, POPULAR_TAGS, QUESTIONS

# Сколько вопросов показывать на одной странице списка
PER_PAGE = 5

# ограничения формы «Задать вопрос»
TITLE_MAX_LENGTH = 200
TEXT_MAX_LENGTH = 10000
TAG_MAX_LENGTH = 30
TAGS_MAX_COUNT = 3

# Допустимые символы в теге.
# \w — это буквы (в том числе кириллица), цифры и подчёркивание.
# Слэш и пробелы ЗАПРЕЩЕНЫ: иначе тег нельзя подставить в адрес
# /tag/<tag_name>/ и шаблон упадёт с NoReverseMatch.
TAG_RE = re.compile(r'^[\w+#.\-]+$', re.UNICODE)


# ---------------------------------------------------------------------------
# Вспомогательные функции
# ---------------------------------------------------------------------------

def paginate(objects_list, request, per_page=PER_PAGE):
    """Разбивает список на страницы и возвращает текущую.

    Отдельная функция нужна, чтобы не писать одно и то же в каждой вьюхе:
    пагинация нужна и на главной, и в «популярных», и на странице тега,
    и у ответов под вопросом.

    Возвращает объект Page (у него есть .object_list, .number,
    .has_previous, .has_next, .paginator и т.д.).

    Номер страницы берётся из GET-параметра ?page=...

    Обработка «плохих» номеров страницы — любой такой номер приводится
    к значению по умолчанию, то есть к первой странице:
      * параметра нет          -> 1
      * page=abc (не число)    -> 1
      * page=-5, page=0        -> 1
      * page=999999 (больше,
        чем страниц всего)     -> 1
      * page=3.5 (дробное)     -> 1
    Ни один из этих случаев не должен приводить к ошибке 500.
    """
    paginator = Paginator(objects_list, per_page)

    raw_page = request.GET.get('page')
    try:
        page_number = int(raw_page)
    except (TypeError, ValueError):
        # None (параметра нет), «abc», «3.5» и любая нечисловая строка
        page_number = 1

    # Всё, что вышло за пределы существующих страниц, — на первую.
    if not 1 <= page_number <= paginator.num_pages:
        page_number = 1

    page_obj = paginator.get_page(page_number)

    # Заранее считаем номера для пагинатора: не весь диапазон страниц,
    # а «окно» вокруг текущей (1 … 4 5 6 … 20). Это дешевле, чем
    # перебирать в шаблоне page_range на базе с десятками тысяч страниц.
    # get_elided_page_range() возвращает генератор, поэтому превращаем его
    # в обычный список, удобный для {% for %} в шаблоне.
    page_obj.page_links = _elided_links(paginator, page_number)
    return page_obj


def _elided_links(paginator, number, on_each_side=2, on_ends=1):
    """Список ссылок пагинатора вида [1, «…», 4, 5, 6, «…», 20]."""
    links = []
    for item in paginator.get_elided_page_range(
        number, on_each_side=on_each_side, on_ends=on_ends
    ):
        if item == paginator.ELLIPSIS:
            links.append({'ellipsis': True})
        else:
            links.append({'number': item, 'ellipsis': False})
    return links


def _context(**extra):
    """Общий контекст для всех страниц: данные правой колонки + переданное."""
    context = {
        'popular_tags': POPULAR_TAGS,
        'best_members': BEST_MEMBERS,
    }
    context.update(extra)
    return context


def _get_question_or_404(question_id):
    """Ищет вопрос по id; если такого нет — отдаём 404, а не 500."""
    for question in QUESTIONS:
        if question['id'] == question_id:
            return question
    raise Http404(f'Вопрос с id={question_id} не найден')


def _parse_tags(raw):
    """Разбирает строку тегов из формы.

    Возвращает (tags, errors):
      tags   — список корректных тегов (не больше TAGS_MAX_COUNT);
      errors — список сообщений об ошибках для поля «Теги».

    Тег, который нельзя вставить в адрес /tag/<tag_name>/, отбрасывается
    ДО сохранения — иначе шаблон не сможет построить ссылку
    {% url 'tag' tag %} и страница упадёт с NoReverseMatch (500).
    """
    errors = []
    parts = [part.strip() for part in raw.split(',')]
    tags = [part for part in parts if part]

    if len(tags) > TAGS_MAX_COUNT:
        errors.append(
            f'Можно указать не больше {TAGS_MAX_COUNT} тегов, '
            f'а вы ввели {len(tags)}.'
        )

    valid = []
    for tag in tags:
        if len(tag) > TAG_MAX_LENGTH:
            errors.append(
                f'Тег «{tag[:TAG_MAX_LENGTH]}…» длиннее {TAG_MAX_LENGTH} символов.'
            )
        elif not TAG_RE.match(tag):
            errors.append(
                f'Тег «{tag}» содержит недопустимые символы. '
                f'Разрешены буквы, цифры и символы + # . - _; слэш и пробел нельзя.'
            )
        else:
            valid.append(tag)

    return valid[:TAGS_MAX_COUNT], errors


# ---------------------------------------------------------------------------
# Страницы со списками вопросов
# ---------------------------------------------------------------------------

def index(request):
    """Главная: все вопросы, по PER_PAGE штук на страницу."""
    page_obj = paginate(QUESTIONS, request)
    return render(request, 'questions/index.html', _context(
        questions=page_obj.object_list,
        page_obj=page_obj,
    ))


def hot(request):
    """Популярные вопросы: те же данные, но отсортированные по рейтингу."""
    hot_questions = sorted(QUESTIONS, key=lambda question: question['votes'], reverse=True)
    page_obj = paginate(hot_questions, request)
    return render(request, 'questions/hot.html', _context(
        questions=page_obj.object_list,
        page_obj=page_obj,
    ))


def tag(request, tag_name):
    """Все вопросы с выбранным тегом."""
    tagged = [
        question for question in QUESTIONS
        if tag_name.lower() in (t.lower() for t in question['tags'])
    ]
    page_obj = paginate(tagged, request)
    return render(request, 'questions/tag.html', _context(
        questions=page_obj.object_list,
        page_obj=page_obj,
        tag_name=tag_name,
    ))


# ---------------------------------------------------------------------------
# Одна страница вопроса
# ---------------------------------------------------------------------------

def question_detail(request, question_id):
    """Страница вопроса: сам вопрос + ответы (тоже с пагинацией)."""
    question = _get_question_or_404(question_id)
    answers = ANSWERS.get(question_id, [])

    page_obj = paginate(answers, request, per_page=4)

    return render(request, 'questions/question.html', _context(
        question=question,
        answers=page_obj.object_list,
        answers_total=len(answers),
        page_obj=page_obj,
    ))


# ---------------------------------------------------------------------------
# Формы
# ---------------------------------------------------------------------------

def ask(request):
    """Форма «Задать вопрос».

    GET  — показать пустую форму;
    POST — проверить данные, сохранить вопрос и уйти на его страницу.
    Если данные некорректны — та же форма с ошибками и введёнными значениями.
    """
    form = {'title': '', 'text': '', 'tags': ''}
    errors = {}

    if request.method == 'POST':
        form = {
            'title': (request.POST.get('title') or '').strip(),
            'text': (request.POST.get('text') or '').strip(),
            'tags': (request.POST.get('tags') or '').strip(),
        }

        if not form['title']:
            errors['title'] = ['Заголовок обязателен.']
        elif len(form['title']) > TITLE_MAX_LENGTH:
            errors['title'] = [f'Заголовок не длиннее {TITLE_MAX_LENGTH} символов.']

        if not form['text']:
            errors['text'] = ['Текст вопроса обязателен.']

        tags, tag_errors = _parse_tags(form['tags'])
        if tag_errors:
            errors['tags'] = tag_errors

        if not errors:
            new_id = max((question['id'] for question in QUESTIONS), default=0) + 1

            QUESTIONS.insert(0, {
                'id': new_id,
                'title': form['title'],
                'text': form['text'],
                'tags': tags or ['без-тега'],
                'votes': 0,
                'answers_count': 0,
                'author': {
                    'name': 'Вы',
                    'avatar': 'questions/img/avatar-ip.svg',
                    'reputation': 1,
                },
                'created': 'только что',
            })
            ANSWERS[new_id] = []

            return redirect('question', question_id=new_id)

    return render(request, 'questions/ask.html', _context(
        form=form,
        errors=errors,
        has_errors=bool(errors),
    ))


def login_view(request):
    return render(request, 'questions/login.html', _context())


def signup(request):
    return render(request, 'questions/signup.html', _context())


def profile(request):
    return render(request, 'questions/profile.html', _context())
