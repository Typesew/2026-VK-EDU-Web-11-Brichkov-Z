"""Формы авторизации, регистрации и профиля (ТЗ 4).

Принципы из ТЗ 6:
  * вся валидация — в clean()/clean_<поле>(), во вьюхах её нет;
  * создание/изменение сущностей — в save() формы;
  * при ошибках введённые значения сохраняются;
  * пароль проверяется штатными AUTH_PASSWORD_VALIDATORS.
"""

from django import forms
from django.contrib.auth import authenticate, get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.utils.http import url_has_allowed_host_and_scheme

from questions.models import Profile

from .validators import validate_avatar

User = get_user_model()


class LoginForm(forms.Form):
    """Вход по логину и паролю + безопасный редирект на ?next=."""

    username = forms.CharField(
        label='Логин',
        max_length=150,
        widget=forms.TextInput(attrs={'autofocus': True, 'autocomplete': 'username'}),
    )
    password = forms.CharField(
        label='Пароль',
        widget=forms.PasswordInput(attrs={'autocomplete': 'current-password'}),
    )
    next = forms.CharField(widget=forms.HiddenInput, required=False)

    def __init__(self, *args, request=None, **kwargs):
        self.request = request
        super().__init__(*args, **kwargs)
        if request is not None and not self.is_bound:
            self.fields['next'].initial = request.GET.get('next', '')

    def clean(self):
        data = super().clean()
        user = authenticate(
            self.request,
            username=data.get('username'),
            password=data.get('password'),
        )
        if user is None:
            raise ValidationError('Неверный логин или пароль.')
        self.user = user
        return data

    def clean_next(self):
        """Разрешаем редирект только внутрь своего сайта (защита от open redirect).

        Сторонний адрес вроде https://evil.example/ отбрасывается и заменяется
        на главную страницу.
        """
        target = self.cleaned_data.get('next') or ''
        if target and url_has_allowed_host_and_scheme(
            url=target,
            allowed_hosts={self.request.get_host()},
            require_https=self.request.is_secure(),
        ):
            return target
        return '/'


class SignupForm(forms.Form):
    """Регистрация: создаёт User и связанный Profile."""

    username = forms.CharField(label='Логин', max_length=150)
    email = forms.EmailField(label='Email', max_length=254)
    first_name = forms.CharField(label='Имя', max_length=150, required=False)
    password = forms.CharField(
        label='Пароль',
        widget=forms.PasswordInput(attrs={'autocomplete': 'new-password'}),
    )
    password2 = forms.CharField(
        label='Повторите пароль',
        widget=forms.PasswordInput(attrs={'autocomplete': 'new-password'}),
    )

    def clean_username(self):
        username = self.cleaned_data['username']
        if User.objects.filter(username__iexact=username).exists():
            raise ValidationError('Пользователь с таким логином уже существует.')
        return username

    def clean_email(self):
        email = self.cleaned_data['email']
        if User.objects.filter(email__iexact=email).exists():
            raise ValidationError('Этот email уже используется.')
        return email

    def clean(self):
        data = super().clean()
        password = data.get('password')

        if password and data.get('password2') and password != data['password2']:
            self.add_error('password2', 'Пароли не совпадают.')

        if password:
            # стандартные валидаторы Django из AUTH_PASSWORD_VALIDATORS
            candidate = User(
                username=data.get('username', ''),
                email=data.get('email', ''),
                first_name=data.get('first_name', ''),
            )
            try:
                validate_password(password, user=candidate)
            except ValidationError as error:
                self.add_error('password', error)
        return data

    def save(self):
        """Создаёт пользователя и его профиль (ТЗ 4.1)."""
        user = User.objects.create_user(
            username=self.cleaned_data['username'],
            email=self.cleaned_data['email'],
            first_name=self.cleaned_data['first_name'],
            password=self.cleaned_data['password'],
        )
        Profile.objects.get_or_create(user=user)
        return user


class ProfileForm(forms.ModelForm):
    """Редактирование профиля: email, ник (username) и аватар."""

    username = forms.CharField(label='Никнейм', max_length=150)
    email = forms.EmailField(label='Email', max_length=254)
    # ТЗ 7: поле файла в форме описывается как django.forms.ImageField —
    # ImageField дополнительно проверяет, что загружен именно рисунок.
    avatar = forms.ImageField(
        label='Аватар',
        required=False,
        widget=forms.FileInput(attrs={'accept': 'image/*'}),
        help_text='PNG, JPG, GIF или WEBP размером до 2 МБ.',
    )

    class Meta:
        model = Profile
        fields = ('avatar',)
        labels = {'avatar': 'Аватар'}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance.pk:
            # предзаполняем поля пользователя (ТЗ 4.1)
            self.fields['username'].initial = self.instance.user.username
            self.fields['email'].initial = self.instance.user.email

    def clean_username(self):
        username = self.cleaned_data['username']
        users = User.objects.filter(username__iexact=username)
        if self.instance.pk:
            users = users.exclude(pk=self.instance.user_id)
        if users.exists():
            raise ValidationError('Такой ник уже занят.')
        return username

    def clean_email(self):
        email = self.cleaned_data['email']
        users = User.objects.filter(email__iexact=email)
        if self.instance.pk:
            users = users.exclude(pk=self.instance.user_id)
        if users.exists():
            raise ValidationError('Этот email уже используется.')
        return email

    def clean_avatar(self):
        avatar = self.cleaned_data.get('avatar')
        if avatar and hasattr(avatar, 'content_type'):
            validate_avatar(avatar)
        return avatar

    def save(self, commit=True):
        """Сохраняет и профиль, и связанного пользователя."""
        profile = super().save(commit=False)
        user = profile.user
        user.username = self.cleaned_data['username']
        user.email = self.cleaned_data['email']
        if commit:
            user.save()
            profile.save()
        return profile
