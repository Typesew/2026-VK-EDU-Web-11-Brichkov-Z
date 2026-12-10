"""Небольшие шаблонные фильтры приложения questions."""

from django import template

register = template.Library()


@register.filter
def vote_of(votes, key):
    """Голос текущего пользователя за объект: {id: ±1} → значение или 0."""
    if not votes:
        return 0
    return votes.get(key, 0)


@register.filter
def add_class(field, css_classes):
    """Добавляет CSS-классы виджету поля формы (стили Bootstrap)."""
    existing = field.field.widget.attrs.get('class', '')
    attrs = {'class': f'{existing} {css_classes}'.strip()}
    return field.as_widget(attrs=attrs)
