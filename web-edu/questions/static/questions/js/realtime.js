/* Real-time обновления страницы вопроса через Centrifugo (ТЗ 5 ДЗ5).
 *
 * Браузер подключается к Centrifugo по websocket с connection-токеном и
 * подписывается на канал вопроса. Когда кто-то добавляет ответ, бэкенд
 * (celery-таска) публикует сообщение с готовым HTML карточки ответа.
 *
 * Сценарии:
 *   - пользователь на первой странице → карточка добавляется в список;
 *   - ответов не было → пустое состояние убирается, появляется первый ответ;
 *   - пользователь на другой странице → alert без вставки в список.
 */

(function () {
    'use strict';

    var list = document.getElementById('answers-list');
    if (!list || typeof Centrifuge === 'undefined') {
        return;
    }

    var token = list.dataset.token;
    var wsUrl = list.dataset.wsUrl;
    var channel = list.dataset.channel;
    var page = parseInt(list.dataset.page || '1', 10);
    var counter = document.getElementById('answers-count');
    var isAuthenticated = document.body.dataset.authenticated === '1';

    if (!token || !wsUrl || !channel) {
        return;
    }

    /* кнопки голосования в карточке из real-time отрендерены как гостевые —
       если читатель авторизован, включаем их */
    function prepareCard(card) {
        if (!isAuthenticated) {
            return card;
        }
        card.querySelectorAll('.vote-btn[disabled]').forEach(function (button) {
            button.disabled = false;
            button.removeAttribute('title');
        });
        return card;
    }

    function appendAnswer(payload) {
        var emptyState = list.querySelector('.empty-state');
        if (emptyState) {
            emptyState.remove();   // был единственный ответ — пустого состояния больше нет
        }

        var holder = document.createElement('div');
        holder.innerHTML = (payload.html || '').trim();
        var card = holder.firstElementChild;

        if (!card) {
            return;
        }
        if (document.getElementById(card.id)) {
            return;   // такой ответ уже на странице
        }

        list.appendChild(prepareCard(card));

        if (counter && typeof payload.answers_count !== 'undefined') {
            counter.textContent = payload.answers_count;
        }

        card.classList.add('is-fresh');
        window.setTimeout(function () {
            card.classList.remove('is-fresh');
        }, 2000);
        card.scrollIntoView({ behavior: 'smooth', block: 'center' });
    }

    var centrifuge = new Centrifuge(wsUrl, { token: token });
    var subscription = centrifuge.newSubscription(channel);

    subscription.on('publication', function (context) {
        var payload = (context && context.data) || {};

        if (page === 1) {
            appendAnswer(payload);
        } else {
            window.alert('На этот вопрос только что добавили новый ответ. ' +
                'Он появится на первой странице — обновите страницу, чтобы увидеть его.');
        }
    });

    subscription.on('error', function (context) {
        console.warn('centrifugo: ошибка подписки', context);
    });

    centrifuge.on('error', function (context) {
        console.warn('centrifugo: ошибка соединения', context);
    });

    subscription.subscribe();
    centrifuge.connect();
})();
