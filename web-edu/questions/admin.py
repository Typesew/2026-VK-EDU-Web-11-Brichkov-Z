"""Настройка админки Django (ТЗ 3.2).

Требования ТЗ и что здесь сделано:
  * админка на русском — LANGUAGE_CODE = 'ru-ru' в settings + verbose_name
    у всех моделей и полей;
  * в списках заданы list_display, search_fields, list_filter;
  * у пользователя — Inline с профилем, у вопроса — Inline с ответами;
  * нет N+1: list_select_related, autocomplete_fields вместо тяжёлых
    выпадающих списков на 10 000 тегов/пользователей.
"""

from django.contrib import admin
from django.contrib.auth import get_user_model
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.db.models import Count

from .models import Answer, AnswerLike, Profile, Question, QuestionLike, Tag

User = get_user_model()

admin.site.site_header = 'AskMe — администрирование'
admin.site.site_title = 'AskMe'
admin.site.index_title = 'Управление данными сайта'


# ---------------------------------------------------------------------------
# Пользователь + профиль (Inline, ТЗ 3.2)
# ---------------------------------------------------------------------------

class ProfileInline(admin.StackedInline):
    model = Profile
    fk_name = 'user'
    max_num = 1
    can_delete = False
    verbose_name = 'профиль'
    verbose_name_plural = 'профиль'
    fields = ('avatar', 'bio')


class UserAdmin(BaseUserAdmin):
    inlines = (ProfileInline,)
    list_display = ('id', 'username', 'email', 'is_staff', 'is_active', 'questions_count')
    list_filter = ('is_staff', 'is_superuser', 'is_active')
    search_fields = ('username', 'email', 'first_name', 'last_name')

    def get_queryset(self, request):
        # один запрос: количество вопросов считаем в БД, а не в шаблоне
        return super().get_queryset(request).annotate(_questions=Count('questions'))

    @admin.display(description='вопросов', ordering='_questions')
    def questions_count(self, obj):
        return obj._questions


admin.site.unregister(User)
admin.site.register(User, UserAdmin)


# ---------------------------------------------------------------------------
# Теги
# ---------------------------------------------------------------------------

@admin.register(Tag)
class TagAdmin(admin.ModelAdmin):
    list_display = ('id', 'name', 'questions_count', 'created_at')
    list_display_links = ('id', 'name')
    search_fields = ('name',)
    list_filter = ('created_at',)
    date_hierarchy = 'created_at'
    ordering = ('name',)

    def get_queryset(self, request):
        return super().get_queryset(request).annotate(_questions=Count('questions'))

    @admin.display(description='вопросов', ordering='_questions')
    def questions_count(self, obj):
        return obj._questions


# ---------------------------------------------------------------------------
# Вопросы + ответы (Inline, ТЗ 3.2)
# ---------------------------------------------------------------------------

class AnswerInline(admin.TabularInline):
    model = Answer
    fk_name = 'question'
    extra = 0
    fields = ('author', 'text', 'is_correct', 'rating', 'created_at')
    # рейтинг ответа считается по лайкам — в инлайне он только для просмотра,
    # иначе форма требовала бы его при создании ответа
    readonly_fields = ('rating', 'created_at')
    autocomplete_fields = ('author',)
    ordering = ('-is_correct', '-rating')
    show_change_link = True


@admin.register(Question)
class QuestionAdmin(admin.ModelAdmin):
    list_display = ('id', 'title', 'author', 'rating', 'answers_count', 'is_active', 'created_at')
    list_display_links = ('id', 'title')
    search_fields = ('title', 'text', 'author__username')
    list_filter = ('is_active',)
    date_hierarchy = 'created_at'
    ordering = ('-created_at',)
    # COUNT(*) по 100 000 строк на каждой странице не нужен
    show_full_result_count = False
    # вместо выпадающего списка на 10 000 пользователей/тегов — поиск с автодополнением
    autocomplete_fields = ('author', 'tags')
    inlines = (AnswerInline,)
    # автор и его профиль — одним JOIN, иначе по запросу на строку списка
    list_select_related = ('author', 'author__profile')
    readonly_fields = ('rating', 'answers_count', 'created_at')
    fieldsets = (
        (None, {'fields': ('title', 'text', 'author', 'tags')}),
        ('Состояние', {'fields': ('is_active', 'rating', 'answers_count', 'created_at')}),
    )


# ---------------------------------------------------------------------------
# Ответы
# ---------------------------------------------------------------------------

@admin.register(Answer)
class AnswerAdmin(admin.ModelAdmin):
    list_display = ('id', 'question', 'author', 'is_correct', 'rating', 'created_at')
    list_display_links = ('id',)
    search_fields = ('text', 'author__username', 'question__title')
    # сортировка по индексированному created_at, а не по Meta.ordering:
    # иначе СУБД сортирует весь миллион ответов
    ordering = ('-created_at',)
    list_filter = ('is_correct',)
    show_full_result_count = False
    autocomplete_fields = ('question', 'author')
    list_select_related = ('question', 'author')
    readonly_fields = ('rating', 'created_at')


# ---------------------------------------------------------------------------
# Профили
# ---------------------------------------------------------------------------

@admin.register(Profile)
class ProfileAdmin(admin.ModelAdmin):
    list_display = ('id', 'user', 'avatar', 'bio')
    list_display_links = ('id', 'user')
    search_fields = ('user__username', 'user__email', 'bio')
    list_filter = ('user__is_staff',)
    autocomplete_fields = ('user',)
    list_select_related = ('user',)


# ---------------------------------------------------------------------------
# Лайки
# ---------------------------------------------------------------------------

@admin.register(QuestionLike)
class QuestionLikeAdmin(admin.ModelAdmin):
    list_display = ('id', 'user', 'question', 'value', 'created_at')
    list_display_links = ('id',)
    search_fields = ('user__username', 'question__title')
    list_filter = ('value',)
    ordering = ('-created_at',)
    show_full_result_count = False
    autocomplete_fields = ('user', 'question')
    list_select_related = ('user', 'question')
    readonly_fields = ('created_at',)


@admin.register(AnswerLike)
class AnswerLikeAdmin(admin.ModelAdmin):
    list_display = ('id', 'user', 'answer', 'value', 'created_at')
    list_display_links = ('id',)
    search_fields = ('user__username', 'answer__text')
    list_filter = ('value',)
    ordering = ('-created_at',)
    show_full_result_count = False
    autocomplete_fields = ('user', 'answer')
    list_select_related = ('user', 'answer')
    readonly_fields = ('created_at',)
