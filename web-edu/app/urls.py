"""Корневая конфигурация URL проекта AskMe."""

from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path('admin/', admin.site.urls),
    # авторизация и профиль живут в отдельном приложении core (ТЗ 4.2)
    path('', include('core.urls')),
    # остальные страницы — приложение questions
    path('', include('questions.urls')),
]

if settings.DEBUG:
    # django-debug-toolbar подключается только при DEBUG=True (ТЗ 6)
    urlpatterns += [path('__debug__/', include('debug_toolbar.urls'))]

    # раздача загруженных пользователями файлов в режиме разработки
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
