# Проверка локальной сборки Forma

Проверки выполнялись на отдельном локальном стенде с PostgreSQL 18 и `AI_MODE=mock`. Результаты ниже относятся к коду в ветке `final/courses`. Повторяемые команды приведены в [README](../README.md).

| Область | Результат |
| --- | --- |
| Приёмка | `434 of 434 as expected` два запуска подряд. В чистом клоне ещё по одному успешному прогону до и после `docker compose down` и нового `up` |
| База и файлы | `alembic check` не обнаружил расхождений. После перезапуска осталось 39 файлов по 503 197 байт. Отдельная база показа содержит 12 курсов, 8 профилей студентов и 4 учётные записи |
| Модульные проверки | 24 теста Python, 28 тестов Vitest (включая регрессионные проверки `safeNext` и `loginPath` по SEC-07 / FR-04). Ruff, ESLint и production-сборка Next.js прошли без ошибок |
| Chrome | Регистрация и вход с возвратом на урок, обновление страницы, выход, проверка роли студента, фильтры, пагинация, избранное, запись и отмена, переключение отметок, переход к следующему уроку, три режима ассистента |
| Проигрыватель | Воспроизведение H.264 1280×720, перемотка к 8,2 секунды, сохранение прогресса после обновления страницы |
| Администратор | Создание и редактирование курса, отказ в загрузке с кодом 415, повторная загрузка в тот же черновик, замена, удаление и проверка количества файлов |
| Обновления | В двух окнах менялось число записей. После остановки API страница показывала reconnecting…, после запуска вернулась в online. Новая вкладка при недоступном API показала сообщение и Retry |
| Адаптивность | В Chrome при ширине 360 px проверены каталог, курс, урок, вход, профиль, избранное, мои курсы и ассистент. В админке проверены таблицы и диалоги. Lighthouse Accessibility дал 100/100 на /courses, /courses/modern-frontend и /login |
| Зависимости | pip-audit и npm audit --omit=dev не обнаружили известных уязвимостей в проверенном наборе |
| Изолированная проверка production | На пустой базе появился один администратор. Документация отключена, интроспекция запрещена, учебный пароль отклоняется. Для live без ключа три AI-маршрута вернули 503. Проверена конфигурация Caddy |

Gitleaks 8.24.3 при проверке истории пометил выражение `docs_url=None` рядом с путём OpenAPI в [api/main.py](../api/main.py). Это параметр FastAPI, который отключает документацию в production. В этой строке нет ключа или пароля.

## Проверка на VPS и CI на main

Для версии `dd704e7` прошла [проверка GitHub Actions](https://github.com/37822-glitch/course-catalog-team/actions/runs/50665484561). После слияния [PR #1](https://github.com/37822-glitch/course-catalog-team/pull/1) в `main` (`459a571`) повторно прошёл зелёный [Verify на main](https://github.com/37822-glitch/course-catalog-team/actions/runs/50867287472) (`434 of 434 as expected`, `alembic check` без расхождений). На VPS проверены [каталог](https://asyncmesh.net/courses) с 12 курсами и 39 уроками, [доступность API](https://api.asyncmesh.net/health), вход администратора, запрос GraphQL и обмен `ping` и `pong` через WSS. Запрос первых десяти байт видео с действующей сессией вернул HTTP 206, гостевой запрос вернул 401. В production отключены интроспекция GraphQL и страницы документации FastAPI.

## Дополнительные проверки безопасности и отказоустойчивости (PR #12)

| Проверка | Требование | Свежий результат |
| --- | --- | --- |
| Аудит зависимостей | SEC-13 | `npm audit --omit=dev --prefix web` — `found 0 vulnerabilities`; `pip-audit -r api/requirements.txt` — `No known vulnerabilities found` |
| Истечение сессии (`ACCESS_TOKEN_MINUTES=1`) | FR-04, SEC-07 | До истечения минуты `/my-courses` и `/api/courses/modern-frontend/progress` возвращают `200`. Через 65 секунд API возвращает `401 Invalid or expired token`, клиент перенаправляет на `/login?next=<page>` с сообщением `Session expired`, а после повторного входа возвращает пользователя на исходную страницу. Регрессионные тесты `safeNext` и `loginPath` (`https://evil.example`, `//evil.example`, `javascript:`) добавлены в `web/tests/access.test.ts` (28/28 Vitest) |
| Остановка БД и гигиена логов | SEC-12 | После `docker compose stop db` запрос `GET /courses` вернул `HTTP 503 Service Unavailable` (`application/problem+json`, `Database temporarily unavailable.`) без стектрейса. После прогона `python check_all.py` (`434 of 434 as expected`) аудит 116 строк `docker compose logs api` не выявил ни паролей, ни JWT, ни заголовков `Bearer`, ни ключей OpenAI, ни WebSocket-билетов, ни текстов запросов к AI |
| Ассистент и live-режим AI | AI-01–05 | В детерминированном `mock`-режиме все сценарии Recommend / Search / Ask и отказ при отсутствии источников (`French pastry`) проходят в `check_all.py` и CI на `main`. Диагностика неполной индексации в `live`-режиме дополнительно закрывается в [PR #8](https://github.com/37822-glitch/course-catalog-team/pull/8) ([задача #5](https://github.com/37822-glitch/course-catalog-team/issues/5)). Распределение вклада и ревью команды зафиксированы в [TEAM.md](TEAM.md) |
