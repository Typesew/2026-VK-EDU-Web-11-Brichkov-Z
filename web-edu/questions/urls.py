"""Маршруты приложения questions.

Каждый path() — это правило «адрес -> вьюха».
name= нужен, чтобы в шаблонах писать {% url 'index' %} вместо
жёстко прописанных путей — при смене адреса правится только этот файл.
"""

from django.urls import path

from . import views

urlpatterns = [
    # списки вопросов
    path('', views.index, name='index'),
    path('hot/', views.hot, name='hot'),
    path('tag/<str:tag_name>/', views.tag, name='tag'),

    # страница одного вопроса: /question/5/
    path('question/<int:question_id>/', views.question_detail, name='question'),

    # формы и профиль
    path('ask/', views.ask, name='ask'),
    path('login/', views.login_view, name='login'),
    path('signup/', views.signup, name='signup'),
    path('profile/', views.profile, name='profile'),
]
