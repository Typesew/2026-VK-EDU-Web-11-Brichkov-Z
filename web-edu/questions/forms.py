"""Формы приложения questions (ТЗ 5–6).

Требования ТЗ:
  * формы — наследники ModelForm;
  * вся валидация живёт в clean()/clean_<поле>() формы, а не во вьюхе;
  * создание сущностей (включая связанные теги) — в save() формы;
  * при ошибках введённые значения сохраняются (это даёт сам ModelForm).
"""

import re

from django import forms
from django.core.exceptions import ValidationError

from .models import Answer, Question, Tag

TAGS_MAX_COUNT = 3
TAG_MAX_LENGTH = 30

# Разрешены буквы (включая кириллицу), цифры и символы + # . - _
# Слэш запрещён: иначе тег нельзя подставить в адрес /tag/<тег>/.
TAG_RE = re.compile(r'^[\w+#.\-]+$', re.UNICODE)


class QuestionForm(forms.ModelForm):
    """Форма добавления вопроса: заголовок, текст и теги."""

    tags = forms.CharField(
        label='Теги',
        required=False,
        max_length=200,
        widget=forms.TextInput(attrs={'placeholder': 'Например: django, python, шаблоны'}),
        help_text='Не более 3 тегов через запятую. Разрешены буквы, цифры и символы + # . - _',
    )

    class Meta:
        model = Question
        fields = ('title', 'text')
        widgets = {
            'title': forms.TextInput(attrs={
                'placeholder': 'Кратко опишите суть вопроса',
                'maxlength': 200,
            }),
            'text': forms.Textarea(attrs={
                'rows': 10,
                'placeholder': 'Опишите проблему подробно: что делали, что ожидали, что получили…',
            }),
        }

    def __init__(self, *args, author=None, **kwargs):
        # автора передаёт вьюха: из формы его взять неоткуда
        self.author = author
        super().__init__(*args, **kwargs)

    def clean_tags(self):
        """Проверяет теги и возвращает список уже «чистых» названий."""
        raw = self.cleaned_data.get('tags') or ''
        tags = [part.strip() for part in raw.split(',') if part.strip()]

        if len(tags) > TAGS_MAX_COUNT:
            raise ValidationError(
                f'Не более {TAGS_MAX_COUNT} тегов, а вы ввели {len(tags)}.'
            )

        for tag in tags:
            if len(tag) > TAG_MAX_LENGTH:
                raise ValidationError(
                    f'Тег «{tag[:TAG_MAX_LENGTH]}…» длиннее {TAG_MAX_LENGTH} символов.'
                )
            if not TAG_RE.match(tag):
                raise ValidationError(
                    f'Тег «{tag}» содержит недопустимые символы. '
                    f'Разрешены буквы, цифры и символы + # . - _; слэш и пробел нельзя.'
                )
        return tags

    def save(self, commit=True):
        """Создаёт вопрос вместе с тегами (ТЗ 6.2: логика — в save())."""
        question = super().save(commit=False)
        if self.author is not None:
            question.author = self.author

        if commit:
            question.save()
            tag_objects = []
            for name in self.cleaned_data.get('tags', []):
                # iexact, чтобы «Django» и «django» были одним тегом,
                # а не двумя записями с разным регистром
                tag, _ = Tag.objects.get_or_create(
                    name__iexact=name, defaults={'name': name}
                )
                tag_objects.append(tag)
            question.tags.set(tag_objects)
        return question


class AnswerForm(forms.ModelForm):
    """Форма добавления ответа: только текст."""

    class Meta:
        model = Answer
        fields = ('text',)
        widgets = {
            'text': forms.Textarea(attrs={
                'rows': 5,
                'placeholder': 'Опишите решение…',
                'maxlength': 5000,
            }),
        }

    def __init__(self, *args, question=None, author=None, **kwargs):
        self.question = question
        self.author = author
        super().__init__(*args, **kwargs)

    def save(self, commit=True):
        answer = super().save(commit=False)
        if self.question is not None:
            answer.question = self.question
        if self.author is not None:
            answer.author = self.author
        if commit:
            answer.save()
        return answer


class VoteForm(forms.Form):
    """Параметры AJAX-запроса «лайк/дизлайк» (ТЗ 8.1)."""

    VOTE_TYPES = (
        ('like', 'like'),
        ('dislike', 'dislike'),
    )

    id = forms.IntegerField(min_value=1, label='id')
    type = forms.ChoiceField(choices=VOTE_TYPES, label='тип')


class CorrectAnswerForm(forms.Form):
    """Параметры AJAX-запроса «отметить правильный ответ» (ТЗ 8.1)."""

    question_id = forms.IntegerField(min_value=1, label='вопрос')
    answer_id = forms.IntegerField(min_value=1, label='ответ')
