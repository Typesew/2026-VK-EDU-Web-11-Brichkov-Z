from django.apps import AppConfig


class QuestionsConfig(AppConfig):
    name = 'questions'
    verbose_name = 'Вопросы и ответы'

    def ready(self):
        # подключаем сигналы (создание профиля для нового пользователя)
        from . import signals  # noqa: F401
