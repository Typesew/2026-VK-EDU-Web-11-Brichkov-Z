"""Вьюхи проекта AskMe (ДЗ3).

Правило ТЗ 4 — во вьюхах нет бизнес-логики:

  * какие бывают вопросы (новые / лучшие / по тегу) — QuestionManager в models.py;
  * полный путь к вопросу — Question.get_absolute_url();
  * данные для правой колонки — контекст-процессор questions.context_processors;
  * пагинация — отдельная функция paginate() ниже.

Поэтому каждая вьюха занимает 4–6 строк.
"""

from django.core.paginator import Paginator
from django.shortcuts import get_object_or_404, render

from .models import Question, Tag

PER_PAGE = 5
ANSWERS_PER_PAGE = 5


# ---------------------------------------------------------------------------
# Пагинация
# ---------------------------------------------------------------------------

def paginate(objects_list, request, per_page=PER_PAGE):
    """Разбивает queryset на страницы и возвращает текущую.

    Номер страницы берётся из GET-параметра ?page=...
    Любое «плохое» значение (нет параметра, abc, 0, -3, 3.5, больше числа
    страниц) приводится к значению по умолчанию — первой странице.

    Дополнительно в page_obj.page_links кладётся готовый список номеров
    для пагинатора: get_elided_page_range() отдаёт не весь диапазон страниц,
    а «окно» вокруг текущей (1 … 48 49 50 51 52 … 200).
    """
    paginator = Paginator(objects_list, per_page)

    try:
        page_number = int(request.GET.get('page'))
    except (TypeError, ValueError):
        page_number = 1

    if not 1 <= page_number <= paginator.num_pages:
        page_number = 1

    page_obj = paginator.get_page(page_number)
    page_obj.page_links = _elided_links(paginator, page_number)
    return page_obj


def _elided_links(paginator, number, on_each_side=2, on_ends=1):
    """Превращает генератор get_elided_page_range() в список для шаблона."""
    links = []
    for item in paginator.get_elided_page_range(
        number, on_each_side=on_each_side, on_ends=on_ends
    ):
        if item == paginator.ELLIPSIS:
            links.append({'ellipsis': True})
        else:
            links.append({'number': item, 'ellipsis': False})
    return links


# ---------------------------------------------------------------------------
# Списки вопросов
# ---------------------------------------------------------------------------

def index(request):
    """Список новых вопросов (главная страница)."""
    page_obj = paginate(Question.objects.new(), request)
    return render(request, 'questions/index.html', {
        'questions': page_obj.object_list,
        'page_obj': page_obj,
    })


def hot(request):
    """Список «лучших» вопросов — по рейтингу."""
    page_obj = paginate(Question.objects.hot(), request)
    return render(request, 'questions/hot.html', {
        'questions': page_obj.object_list,
        'page_obj': page_obj,
    })


def tag(request, tag_name):
    """Список вопросов по тегу. Несуществующий тег — 404."""
    tag_obj = get_object_or_404(Tag, name__iexact=tag_name)
    page_obj = paginate(Question.objects.by_tag(tag_obj.name), request)
    return render(request, 'questions/tag.html', {
        'tag': tag_obj,
        'questions': page_obj.object_list,
        'page_obj': page_obj,
    })


# ---------------------------------------------------------------------------
# Страница вопроса
# ---------------------------------------------------------------------------

def question_detail(request, question_id):
    """Один вопрос и его ответы. Несуществующий id — 404."""
    question = get_object_or_404(Question, pk=question_id)
    answers = question.answers.select_related('author', 'author__profile')
    page_obj = paginate(answers, request, per_page=ANSWERS_PER_PAGE)
    return render(request, 'questions/question.html', {
        'question': question,
        'answers': page_obj.object_list,
        'page_obj': page_obj,
    })


# ---------------------------------------------------------------------------
# Страницы-формы: на этом этапе сайт только читает данные (ДЗ3),
# создание вопросов и авторизация появятся в ДЗ4.
# ---------------------------------------------------------------------------

def ask(request):
    return render(request, 'questions/ask.html')


def login_view(request):
    return render(request, 'questions/login.html')


def signup(request):
    return render(request, 'questions/signup.html')


def profile(request):
    return render(request, 'questions/profile.html')
