# Команда Forma

Распределение работы на защиту и проверку релиза. В команде три человека, поэтому задачи по данным и безопасности разделены между Frontend и Backend. [Доска задач в GitHub Issues](https://github.com/37822-glitch/course-catalog-team/issues?q=is%3Aissue) содержит и открытые, и закрытые задачи.

| Участник | Зона ответственности | Назначенные задачи |
| --- | --- | --- |
| Ерлан · [37822-glitch](https://github.com/37822-glitch) | DevOps и AI. Запуск с чистого клона, CI, HTTPS, поиск, рекомендации и ответы по каталогу | [#2](https://github.com/37822-glitch/course-catalog-team/issues/2) GIT-01, QA-05, DEP-02 · [#5](https://github.com/37822-glitch/course-catalog-team/issues/5) AI-01, AI-03–05 · [#6](https://github.com/37822-glitch/course-catalog-team/issues/6) DEP-05, SEC-11, SEC-13, DOC-01 |
| Нурмухаммед · [azachtostoboy](https://github.com/azachtostoboy) | Frontend. Навигация, сессия, плеер, состояния интерфейса и репетиция | [#3](https://github.com/37822-glitch/course-catalog-team/issues/3) FR-04, UI-01, SEC-07 · [#7](https://github.com/37822-glitch/course-catalog-team/issues/7) GIT-02, DOC-03, DOC-05 |
| Гайдар · [GaidarSnifsMef](https://github.com/GaidarSnifsMef) | Backend. API, права доступа, PostgreSQL, потоковое видео и WebSocket | [#4](https://github.com/37822-glitch/course-catalog-team/issues/4) SEC-12, RT-01, VID-04–05 |
| Нурмухаммед и Гайдар | Data и Security. Нурмухаммед проверяет границы сессии и безопасный возврат на страницу. Гайдар проверяет владельца записи, доступ к файлам и отказ базы | SEC-01–03, SEC-05–07, SEC-12, API-03, API-06 |

## Подтверждённый вклад

| Участник | Свидетельство в GitHub | Требования и результат |
| --- | --- | --- |
| Ерлан | Автор [PR #1](https://github.com/37822-glitch/course-catalog-team/pull/1), влитого в [main](https://github.com/37822-glitch/course-catalog-team/commit/459a5710b1a799de0a5853b8f6ec42e4dc7cedff) | [FR-01–07, API-01–05](https://github.com/37822-glitch/course-catalog-team/commit/4106f14), [VID-02–05, RT-01–03](https://github.com/37822-glitch/course-catalog-team/commit/e90e229), [AI и FX](https://github.com/37822-glitch/course-catalog-team/commit/8a63f53), [DEP-01–05](https://github.com/37822-glitch/course-catalog-team/commit/38ebc93), [QA-01–05](https://github.com/37822-glitch/course-catalog-team/commit/2cdaacd). [Verify на main](https://github.com/37822-glitch/course-catalog-team/actions/runs/50867287472) прошёл в режиме mock. Статус live указан в [CHECKS](CHECKS.md). |
| Нурмухаммед | [Одобрение PR #1](https://github.com/37822-glitch/course-catalog-team/pull/1#pullrequestreview-6446069799) и слияние | GIT-01. Отдельный авторский PR пока не влит. |
| Гайдар | [Задача #4](https://github.com/37822-glitch/course-catalog-team/issues/4) назначена | Авторский PR пока не влит. |

Назначение задачи и ревью чужого кода не засчитываются как авторский PR. После слияния своего изменения добавьте в таблицу номер этапа, конкретные требования, ссылку на PR, имя другого проверяющего и результат проверки. Для GIT-02 сохраняйте реальную дату и автора каждого изменения.

## Как сдать изменение

1. Возьмите один проверяемый пункт из своей задачи. От актуальной `main` создайте ветку и работайте под своим аккаунтом.
2. В коммите укажите код требования и суть правки. В PR свяжите задачу, объясните причину, приведите шаги проверки и отрицательный сценарий.
3. Попросите другого участника проверить изменения и дождитесь успешного Verify. После одобрения выполните слияние через GitHub. Проверьте новый запуск Verify на `main`.
4. Перед [репетицией](DEMO.md) каждый участник проходит маршрут от браузера до базы и объясняет, как сервер проверяет права.
