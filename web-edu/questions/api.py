"""AJAX-запросы (ТЗ 8).

Все они:
  * принимают только POST;
  * валидируют входные данные формой (ТЗ 8.1);
  * отвечают JSON-документом (ТЗ 8.2), а не HTML-страницей;
  * проверяют, что пользователь авторизован, и возвращают 401 с адресом
    страницы входа — клиент уводит туда пользователя.
"""

from functools import wraps

from django.conf import settings
from django.http import JsonResponse
from django.views.csrf import csrf_failure as default_csrf_failure
from django.views.decorators.http import require_GET

from .forms import CorrectAnswerForm, VoteForm
from .models import Answer, AnswerLike, Question, QuestionLike

SUGGESTIONS_LIMIT = 8
SUGGESTIONS_MIN_LENGTH = 2


# ---------------------------------------------------------------------------
# Вспомогательные функции
# ---------------------------------------------------------------------------

def ajax_login_required(view):
    """Аналог login_required, но для AJAX отвечает JSON-ом со статусом 401."""

    @wraps(view)
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return JsonResponse({
                'ok': False,
                'error': 'Для этого действия нужно войти на сайт.',
                'login_url': f'{settings.LOGIN_URL}?next={request.path}',
            }, status=401)
        return view(request, *args, **kwargs)

    return wrapper


def error_response(message, status=400):
    return JsonResponse({'ok': False, 'error': message}, status=status)


def csrf_failure(request, reason=''):
    """Ошибку CSRF на AJAX-адресах тоже отдаём JSON-ом."""
    if request.path.startswith('/ajax/'):
        return error_response('Отсутствует или неверный CSRF-токен.', status=403)
    return default_csrf_failure(request, reason)


def _apply_vote(model, user, field, target, vote_type):
    """Ставит, меняет или снимает оценку.

    Возвращает состояние для клиента: liked / disliked / none.
    Пара (пользователь, объект) уникальна, поэтому вместо создания второй
    записи оценка сначала ищется и обновляется.
    """
    value = 1 if vote_type == 'like' else -1
    like, created = model.objects.get_or_create(
        user=user,
        defaults={'value': value},
        **{field: target},
    )

    if created:
        state = 'liked' if value == 1 else 'disliked'
    elif like.value == value:
        # повторное нажатие на ту же кнопку — снимаем оценку
        like.delete()
        state = 'none'
    else:
        like.value = value
        like.save()
        state = 'liked' if value == 1 else 'disliked'

    target.refresh_from_db()
    return state


# ---------------------------------------------------------------------------
# Лайк / дизлайк вопроса
# ---------------------------------------------------------------------------

@ajax_login_required
def vote_question(request):
    if request.method != 'POST':
        return error_response('Неверный метод запроса, нужен POST.', status=405)

    form = VoteForm(request.POST)
    if not form.is_valid():
        return error_response('Некорректные параметры запроса.')

    try:
        question = Question.objects.get(pk=form.cleaned_data['id'])
    except Question.DoesNotExist:
        return error_response('Вопрос не найден.', status=404)

    state = _apply_vote(
        QuestionLike, request.user, 'question', question, form.cleaned_data['type']
    )
    return JsonResponse({
        'ok': True,
        'id': question.pk,
        'rating': question.rating,
        'state': state,
    })


# ---------------------------------------------------------------------------
# Лайк / дизлайк ответа
# ---------------------------------------------------------------------------

@ajax_login_required
def vote_answer(request):
    if request.method != 'POST':
        return error_response('Неверный метод запроса, нужен POST.', status=405)

    form = VoteForm(request.POST)
    if not form.is_valid():
        return error_response('Некорректные параметры запроса.')

    try:
        answer = Answer.objects.get(pk=form.cleaned_data['id'])
    except Answer.DoesNotExist:
        return error_response('Ответ не найден.', status=404)

    state = _apply_vote(
        AnswerLike, request.user, 'answer', answer, form.cleaned_data['type']
    )
    return JsonResponse({
        'ok': True,
        'id': answer.pk,
        'rating': answer.rating,
        'state': state,
    })


# ---------------------------------------------------------------------------
# Отметка правильного ответа
# ---------------------------------------------------------------------------

@ajax_login_required
def mark_correct_answer(request):
    if request.method != 'POST':
        return error_response('Неверный метод запроса, нужен POST.', status=405)

    form = CorrectAnswerForm(request.POST)
    if not form.is_valid():
        return error_response('Некорректные параметры запроса.')

    try:
        question = Question.objects.get(pk=form.cleaned_data['question_id'])
    except Question.DoesNotExist:
        return error_response('Вопрос не найден.', status=404)

    if question.author_id != request.user.pk:
        return error_response(
            'Только автор вопроса может выбрать правильный ответ.', status=403
        )

    try:
        answer = Answer.objects.get(
            pk=form.cleaned_data['answer_id'], question=question
        )
    except Answer.DoesNotExist:
        return error_response('Такого ответа у вопроса нет.', status=404)

    # правильный ответ у вопроса может быть только один
    question.answers.exclude(pk=answer.pk).filter(is_correct=True).update(is_correct=False)

    answer.is_correct = not answer.is_correct
    answer.save(update_fields=['is_correct'])

    return JsonResponse({
        'ok': True,
        'answer_id': answer.pk,
        'is_correct': answer.is_correct,
        'question_id': question.pk,
    })


# ---------------------------------------------------------------------------
# Поисковые подсказки (ТЗ 7 ДЗ5)
# ---------------------------------------------------------------------------

@require_GET
def search_suggestions(request):
    """Выпадающий список подсказок под поисковой строкой.

    Поиск идёт по полнотекстовому индексу (см. QuestionManager.search),
    а не по LIKE. Клиент присылает запрос не на каждый символ, а с задержкой
    (debounce) — см. static/questions/js/main.js.
    """
    query = (request.GET.get('q') or '').strip()
    if len(query) < SUGGESTIONS_MIN_LENGTH:
        return JsonResponse({'ok': True, 'results': []})

    questions = Question.objects.search(query)[:SUGGESTIONS_LIMIT]
    return JsonResponse({
        'ok': True,
        'results': [
            {
                'id': question.pk,
                'title': question.title,
                'url': question.get_absolute_url(),
            }
            for question in questions
        ],
    })
