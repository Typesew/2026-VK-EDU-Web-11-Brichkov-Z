"""Маршруты приложения questions.

Каждый path() — это правило «адрес → вьюха».
name= нужен, чтобы в шаблонах писать {% url 'index' %} вместо
жёстко прописанных путей — при смене адреса правится только этот файл.
"""

from django.urls import path

from . import api, views

urlpatterns = [
    # списки вопросов
    path('', views.index, name='index'),
    path('hot/', views.hot, name='hot'),
    path('tag/<str:tag_name>/', views.tag, name='tag'),
    path('search/', views.search, name='search'),

    # страница вопроса и добавление ответа
    path('question/<int:question_id>/', views.question_detail, name='question'),
    path('question/<int:question_id>/answer/', views.answer_create, name='answer_create'),

    # форма добавления вопроса
    path('ask/', views.ask, name='ask'),

    # AJAX: лайки и отметка правильного ответа (ТЗ 8)
    path('ajax/question/vote/', api.vote_question, name='vote_question'),
    path('ajax/answer/vote/', api.vote_answer, name='vote_answer'),
    path('ajax/answer/correct/', api.mark_correct_answer, name='mark_correct_answer'),
    path('ajax/search/', api.search_suggestions, name='search_suggestions'),
]
