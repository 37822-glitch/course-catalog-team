# Проверка локальной сборки Forma

Проверки выполнялись на отдельном локальном стенде с PostgreSQL 18 и `AI_MODE=mock`. Исходный выпуск в `main` — `459a571`. Изменения [PR #12](https://github.com/37822-glitch/course-catalog-team/pull/12) вошли в `main` с коммитом `a772594`. Повторяемые команды приведены в [README](../README.md).

| Область | Результат |
| --- | --- |
| Приёмка | `434 of 434 as expected` два запуска подряд. В чистом клоне ещё по одному успешному прогону до и после `docker compose down` и нового `up` |
| База и файлы | `alembic check` не обнаружил расхождений. После перезапуска осталось 39 файлов по 503 197 байт. Отдельная база показа содержит 12 курсов, 8 профилей студентов и 4 учётные записи |
| Модульные проверки | В первом выпуске прошли 24 теста Python и 20 тестов Vitest. В [Verify для PR #12](https://github.com/37822-glitch/course-catalog-team/actions/runs/50873354471) прошли 24 теста Python и 28 тестов Vitest с учётом новых проверок `safeNext` и `loginPath` по SEC-07 и FR-04. Ruff, ESLint и production-сборка Next.js прошли без ошибок |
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

## Дополнительные проверки безопасности и отказоустойчивости

По [отчёту автора PR #12](https://github.com/37822-glitch/course-catalog-team/pull/12) и повторной проверке ветки при ревью.

| Проверка | Требование | Результат |
| --- | --- | --- |
| Аудит зависимостей | SEC-13 | `npm audit --omit=dev --prefix web` — `found 0 vulnerabilities`; `pip-audit -r api/requirements.txt` — `No known vulnerabilities found` |
| Истечение сессии (`ACCESS_TOKEN_MINUTES=1`) | FR-04, SEC-07 | До истечения минуты `/my-courses` и `/api/courses/modern-frontend/progress` возвращают `200`. Через 65 секунд запрос с просроченным токеном получил 401. При открытии защищённой страницы пользователь видит `Session expired` и возвращается на исходную страницу после входа. При ручной проверке в Chrome внешний `next=https://evil.example` после входа заменён на `/my-courses`. Регрессионные тесты `safeNext` и `loginPath` (`https://evil.example`, `//evil.example`, `javascript:`) добавлены в `web/tests/access.test.ts` (28/28 Vitest) |
| Остановка БД и гигиена логов | SEC-12 | После `docker compose stop db` запрос `GET /courses` вернул `HTTP 503 Service Unavailable` (`application/problem+json`, `Database temporarily unavailable.`) без стектрейса. После прогона `python check_all.py` (`434 of 434 as expected`) аудит 116 строк `docker compose logs api` не выявил ни паролей, ни JWT, ни заголовков `Bearer`, ни ключей OpenAI, ни WebSocket-билетов, ни текстов запросов к AI |
| Ассистент | AI-01–07 | В `mock` проверены Recommend, Search, Ask и пустая выдача для `zzqbmxst` в [check_all.py](../check_all.py). `French pastry` используется в демонстрации. Успешная индексация и ответы с действующим ключом в live остаются в [#5](https://github.com/37822-glitch/course-catalog-team/issues/5). [PR #8](https://github.com/37822-glitch/course-catalog-team/pull/8) проверяет ошибку неполного индекса. |

Роли и подтверждения вклада собраны в [TEAM.md](TEAM.md).

### Браузерная проверка на публичном HTTPS-стенде (FR-04, UI-01, SEC-07)

На `https://asyncmesh.net` проверены выход из аккаунта, переход на `/courses/modern-frontend/lessons/1` с редиректом на `/login?next=%2Fcourses%2Fmodern-frontend%2Flessons%2F1` (`Session expired. Log in to continue.`), возврат на урок после повторного входа и отказ от внешнего `next=https://evil.example` с переходом на `/my-courses` (скриншоты в PR #14).

### Фронтенд-тесты состояний AI Assistant и редиректа при 401 (UI-01, UI-05, AI-04, SEC-07)

В [web/app/assistant/assistant.test.tsx](../web/app/assistant/assistant.test.tsx) добавлены проверки:
- состояние загрузки (`Checking the catalog…`, `aria-busy="true"`, `readOnly`, отключённые кнопки режимов и отправки) и блокировка повторной отправки формы;
- пустой результат поиска с переходом по ссылке `/courses`;
- валидация короткого ввода без отправки запросов в API при вводе и при отправке;
- безопасный редирект `location.assign("/login?next=%2Fassistant")` и сообщение `Session expired` при ответе `401`.

Прогоны: `npm run lint --prefix web` (0 ошибок), `npm test --prefix web` (5 файлов, 35/35 Vitest), `npm run build --prefix web` (production-сборка Next.js и проверка TypeScript без ошибок).
