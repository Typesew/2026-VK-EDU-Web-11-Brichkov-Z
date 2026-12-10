/* AskMe — клиентские скрипты.
 *
 * 1. Лайк / дизлайк вопроса и ответа (AJAX).
 * 2. Отметка правильного ответа автором вопроса (AJAX).
 *
 * Все запросы идут методом POST, с CSRF-токеном и ожидают JSON-ответ.
 * Серверные ошибки (401 — не авторизован, 400/403/405 — неверные данные
 * или недостаточно прав) показываются пользователю.
 */

(function () {
    'use strict';

    var LOGIN_URL = (document.querySelector('meta[name="login-url"]') || {}).content || '/login/';

    function getCookie(name) {
        var cookies = document.cookie ? document.cookie.split(';') : [];
        for (var i = 0; i < cookies.length; i++) {
            var parts = cookies[i].trim().split('=');
            if (parts[0] === name) {
                return decodeURIComponent(parts.slice(1).join('='));
            }
        }
        return null;
    }

    function getCsrfToken() {
        var cookie = getCookie('csrftoken');
        if (cookie) {
            return cookie;
        }
        var input = document.querySelector('[name="csrfmiddlewaretoken"]');
        return input ? input.value : '';
    }

    function goToLogin(loginUrl) {
        window.location.href = loginUrl ||
            (LOGIN_URL + '?next=' + encodeURIComponent(window.location.pathname));
    }

    /* Отправка POST-запроса; сервер отвечает JSON-документом */
    function postForm(url, data) {
        var body = new URLSearchParams();
        Object.keys(data).forEach(function (key) {
            body.append(key, data[key]);
        });

        return fetch(url, {
            method: 'POST',
            credentials: 'same-origin',
            headers: {
                'X-CSRFToken': getCsrfToken(),
                'X-Requested-With': 'XMLHttpRequest',
                'Content-Type': 'application/x-www-form-urlencoded; charset=UTF-8'
            },
            body: body.toString()
        }).then(function (response) {
            return response.json().catch(function () {
                return null;
            }).then(function (payload) {
                if (response.status === 401) {
                    // сессия закончилась — отправляем на страницу входа
                    goToLogin(payload && payload.login_url);
                    return null;
                }
                if (!response.ok || !payload || payload.ok !== true) {
                    var message = (payload && payload.error) ||
                        'Не удалось выполнить запрос (код ' + response.status + ').';
                    throw new Error(message);
                }
                return payload;
            });
        });
    }

    /* ---------- голосование ---------- */

    function paintVoteWidget(widget, state, rating) {
        widget.classList.toggle('is-liked', state === 'liked');
        widget.classList.toggle('is-disliked', state === 'disliked');

        var counter = widget.querySelector('[data-role="rating"]');
        if (counter) {
            counter.textContent = rating;
        }

        widget.querySelectorAll('.vote-btn').forEach(function (button) {
            var isLike = button.dataset.vote === 'like';
            var pressed = (isLike && state === 'liked') || (!isLike && state === 'disliked');
            button.setAttribute('aria-pressed', pressed ? 'true' : 'false');
        });
    }

    document.addEventListener('click', function (event) {
        var button = event.target.closest('.vote-btn');
        if (!button) {
            return;
        }

        var widget = button.closest('.vote-widget');
        if (!widget) {
            return;
        }

        if (widget.dataset.authenticated !== '1') {
            goToLogin();
            return;
        }

        if (widget.dataset.busy === '1') {
            return;
        }
        widget.dataset.busy = '1';

        postForm(widget.dataset.voteUrl, {
            id: widget.dataset.id,
            type: button.dataset.vote
        }).then(function (payload) {
            if (payload) {
                paintVoteWidget(widget, payload.state, payload.rating);
            }
        }).catch(function (error) {
            window.alert(error.message);
        }).finally(function () {
            widget.dataset.busy = '0';
        });
    });

    /* ---------- отметка правильного ответа ---------- */

    document.addEventListener('change', function (event) {
        var input = event.target.closest('.correct-input');
        if (!input) {
            return;
        }

        input.disabled = true;

        postForm(input.dataset.correctUrl, {
            question_id: input.dataset.questionId,
            answer_id: input.dataset.answerId
        }).then(function (payload) {
            if (!payload) {
                return;
            }

            var card = input.closest('.answer-card');
            if (card) {
                card.classList.toggle('is-correct', payload.is_correct);
            }
            input.checked = payload.is_correct;

            // правильный ответ у вопроса один — снимаем отметку с остальных
            document.querySelectorAll('.answer-card').forEach(function (other) {
                if (other === card) {
                    return;
                }
                other.classList.remove('is-correct');
                var otherInput = other.querySelector('.correct-input');
                if (otherInput) {
                    otherInput.checked = false;
                }
            });
        }).catch(function (error) {
            input.checked = !input.checked;
            window.alert(error.message);
        }).finally(function () {
            input.disabled = false;
        });
    });
})();
