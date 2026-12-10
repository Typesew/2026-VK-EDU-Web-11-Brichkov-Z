"""Вьюхи страниц проекта AskMe (ДЗ3–5).

Правило ТЗ: во вьюхах нет бизнес-логики.

  * какие бывают вопросы (новые / лучшие / по тегу) — QuestionManager в models.py;
  * полный путь к вопросу и к ответу — get_absolute_url() моделей;
  * валидация и сохранение форм — в forms.py;
  * данные для правой колонки берутся ИЗ КЕША redis: контекст-процессор
    questions.context_processors.sidebar → questions.sidebar.get_popular_tags()
    и get_best_members(); если кеша нет, они читают БД и обновляют кеш,
    а по расписанию их пересчитывают celery-таски (questions/tasks.py);
  * пагинация — отдельная функция paginate() ниже.

Поэтому каждая вьюха занимает 4–6 строк.
"""

from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from . import centrifugo
from .forms import AnswerForm, QuestionForm
from .models import Answer, AnswerLike, Question, QuestionLike, Tag
from .tasks import publish_new_answer, send_new_answer_email

PER_PAGE = 5
ANSWERS_PER_PAGE = Answer.PAGE_SIZE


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
        'user_votes': QuestionLike.objects.votes_of(request.user, page_obj.object_list),
    })


def hot(request):
    """Список «лучших» вопросов — по рейтингу."""
    page_obj = paginate(Question.objects.hot(), request)
    return render(request, 'questions/hot.html', {
        'questions': page_obj.object_list,
        'page_obj': page_obj,
        'user_votes': QuestionLike.objects.votes_of(request.user, page_obj.object_list),
    })


def search(request):
    """Страница результатов полнотекстового поиска (ТЗ 7 ДЗ5)."""
    query = (request.GET.get('q') or '').strip()
    page_obj = paginate(Question.objects.search(query), request)
    return render(request, 'questions/search.html', {
        'query': query,
        'questions': page_obj.object_list,
        'page_obj': page_obj,
        'user_votes': QuestionLike.objects.votes_of(request.user, page_obj.object_list),
    })


def tag(request, tag_name):
    """Список вопросов по тегу. Несуществующий тег — 404."""
    tag_obj = get_object_or_404(Tag, name__iexact=tag_name)
    page_obj = paginate(Question.objects.by_tag(tag_obj.name), request)
    return render(request, 'questions/tag.html', {
        'tag': tag_obj,
        'questions': page_obj.object_list,
        'page_obj': page_obj,
        'user_votes': QuestionLike.objects.votes_of(request.user, page_obj.object_list),
    })


# ---------------------------------------------------------------------------
# Страница вопроса и добавление ответа
# ---------------------------------------------------------------------------

def _question_context(request, question, answer_form=None):
    """Общий контекст страницы вопроса: и для GET, и при ошибках формы ответа."""
    answers_qs = question.answers.select_related('author', 'author__profile')
    page_obj = paginate(answers_qs, request, per_page=ANSWERS_PER_PAGE)
    return {
        'question': question,
        'answers': page_obj.object_list,
        'page_obj': page_obj,
        'answer_form': answer_form or AnswerForm(),
        'user_votes': AnswerLike.objects.votes_of(request.user, page_obj.object_list),
        'is_question_author': (
            request.user.is_authenticated and question.author_id == request.user.pk
        ),
        # real-time: канал вопроса и connection-токен для centrifugo
        'centrifugo_channel': centrifugo.question_channel(question.pk),
        'centrifugo_token': centrifugo.connection_token(request.user),
    }


def question_detail(request, question_id):
    """Один вопрос и его ответы. Несуществующий id — 404."""
    question = get_object_or_404(Question, pk=question_id)
    return render(request, 'questions/question.html', _question_context(request, question))


@login_required
@require_POST
def answer_create(request, question_id):
    """Добавление ответа (ТЗ 5): ModelForm, после сохранения — редирект с якорем."""
    question = get_object_or_404(Question, pk=question_id)
    form = AnswerForm(request.POST, question=question, author=request.user)
    if form.is_valid():
        answer = form.save()
        # тяжёлую работу делаем в фоне: письмо автору и рассылка в centrifugo
        publish_new_answer.delay(answer.pk)
        send_new_answer_email.delay(answer.pk)
        return redirect(answer.get_absolute_url())
    return render(request, 'questions/question.html', _question_context(request, question, form))


# ---------------------------------------------------------------------------
# Добавление вопроса
# ---------------------------------------------------------------------------

@login_required
def ask(request):
    """Форма «Задать вопрос» (ТЗ 5). После сохранения — страница вопроса."""
    form = QuestionForm(request.POST or None, author=request.user)
    if request.method == 'POST' and form.is_valid():
        question = form.save()
        return redirect(question.get_absolute_url())
    return render(request, 'questions/ask.html', {'form': form})
