"""Вьюхи авторизации, регистрации и профиля (ТЗ 4).

Валидация целиком в формах, здесь только:
  * вызов формы;
  * вход/выход пользователя (login/logout);
  * редиректы.
"""

from django.contrib import messages
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from .forms import LoginForm, ProfileForm, SignupForm


def login_view(request):
    """Вход по логину и паролю с поддержкой ?next=."""
    if request.user.is_authenticated:
        return redirect('index')

    form = LoginForm(request.POST or None, request=request)
    if form.is_valid():
        login(request, form.user)
        return redirect(form.cleaned_data['next'])

    return render(request, 'core/login.html', {'form': form})


def signup_view(request):
    """Регистрация. После успеха — на главную страницу."""
    if request.user.is_authenticated:
        return redirect('index')

    form = SignupForm(request.POST or None)
    if form.is_valid():
        user = form.save()
        login(request, user, backend='django.contrib.auth.backends.ModelBackend')
        messages.success(request, 'Регистрация прошла успешно. Добро пожаловать!')
        return redirect('index')

    return render(request, 'core/signup.html', {'form': form})


@require_POST
def logout_view(request):
    """Выход. Пользователь остаётся на той странице, где нажал «Выйти»."""
    target = request.POST.get('next') or ''
    logout(request)

    if not url_has_allowed_host_and_scheme(
        url=target,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        target = '/'
    return redirect(target or '/')


@login_required
def profile_view(request):
    """Настройки профиля. Доступны только авторизованному пользователю."""
    form = ProfileForm(
        request.POST or None,
        request.FILES or None,
        instance=request.user.profile,
    )
    if form.is_valid():
        form.save()
        messages.success(request, 'Профиль сохранён.')
        return redirect('profile')

    return render(request, 'core/profile.html', {'form': form})
