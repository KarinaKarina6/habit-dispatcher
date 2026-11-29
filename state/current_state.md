Коротко: кодовая часть почти закончена. Есть готовый контракт, рабочий API и готовые TS‑модули для LeCodes. Ещё нет собранного экрана внутри LeCodes и запущенного бэкенда на адресе, доступном платформе.
Что уже есть
1. Контракты — описание «как всё должно работать»
- contracts/decisions.md — правила: сетка 7×3, поля запроса/ответа, конфликты, формула цели, ошибки.
- contracts/optimize.request.json / optimize.response.json — пример single.
- contracts/optimize.pareto.request.json / pareto.response.json — пример pareto на 5 вариантов.
- contracts/openapi.json + openapi-overlay.json — схема API, включая реальную форму ошибки 422.
2. Бэкенд уже работает
- POST /api/v1/optimize считает расписание через PuLP/CBC.
- GET /health для проверки живого сервера.
- Есть CORS, кастомный обработчик 422 в формате {error, detail} и зарезервированный 400.
- Запуск: uv run uvicorn le_codes_hackathon.main:app --reload или uv run le-codes-hackathon.
3. Frontend-kit уже готов к вставке в LeCodes
- frontend-kit/src/api/index.ts — точка входа optimize(body, options).
- client.ts — реальный fetch, таймаут 30 с, отмена через AbortSignal, ошибки ApiError.
- types/api.ts — сгенерирован из OpenAPI, вручную не правится.
- mocks/index.ts — мок берётся импортом из JSON-примеров, не копируется.
- lecodes-mapping.md — таблица «поле формы → JSON» и «JSON → UI».
4. Проверки зелёные
- uv run pytest — 6 тестов прошли.
- Экспорт OpenAPI ничего не меняет, типы перегенерируются без diff.
- git status чистый.
Небольшая оговорка про окружение: здесь npm приходит с Windows, и из WSL npm run typecheck падает с ошибкой CMD.EXE/UNC. Сам TypeScript проходит, если запустить так:
cd frontend-kit
"/mnt/c/Program Files/nodejs/node.exe" node_modules/typescript/bin/tsc --noEmit -p tsconfig.json
В обычном Linux-терминале работает npm run typecheck из README.
Что осталось сделать
1. Запустить бэкенд и сказать LeCodes, где он живёт
Это главное для демо. Нужно:
uv sync
LECODES_ORIGINS=https://<origin-страницы-LeCodes> uv run le-codes-hackathon
Затем в вызове из LeCodes передать абсолютный адрес:
const result = await optimize(body, {
  baseUrl: 'https://<backend-host>/api/v1',
  timeoutMs: 30_000,
  signal,
});
По умолчанию клиент использует относительный /api/v1 — этого недостаточно, если API на другом домене. Если origin бэкенда известен только после деплоя, заменить <BACKEND_ORIGIN> в lecodes-mapping.md и в коде вызова.
2. Собрать сам UI в LeCodes
В репозитории нет React-компонентов — по правилам проекта поставляются только модули и инструкция. В LeCodes нужно сделать:
- Форму запроса: DailyResource, три capacity, список привычек (name/freq/dur/val/hard), два списка конфликтов, mode.
- Результат single: сетку 7×3. Ответ содержит только занятые ячейки — пустые 21 ячейку надоcreate locally and fill from schedule[].day/slot/habit.
- Результат pareto: пять вариантов в том порядке, который вернул API; result — массив из 5.
- Состояния: загрузка, отмена/таймаут, сетевая ошибка, 422 через error.detailText, 400, пустое расписание при статусе не Optimal.
Готовый пример обработки ошибок — в frontend-kit/lecodes-mapping.md, раздел 5.
Если загружать модули в LeCodes по файлам, важны两种方式: либо импорт из src/api/index.ts, либо склейка файлов в порядке:
types/api.ts → api/client.ts → mocks/index.ts → api/index.ts
Отдельно: мок импортирует JSON из ../contracts/, который лежит вне frontend-kit. При копировании только frontend-kit в платформу этот импорт сломается — нужно либо встроить два JSON в модуль, либо загрузить их как ресурсы.
Сейчас USE_MOCK = false, то есть идёт реальный запрос. Для проверки UI без бэкенда временно поставить true; тогда доступна задержка delayMs для проверки состояния загрузки.
3. Прогнать чек-лист интеграции в браузере
Из lecodes-mapping.md, раздел 6, но practically:
1. Отправить оба эталонных запроса → 200, single и 5 решений.
2. Проверить 422: тело {error, detail} — клиент должен показать ошибки полей.
3. Проверить неверный baseUrl → сообщение «Сетевая ошибка» и кнопку повтора.
4. Проверить CORS с реальным origin страницы LeCodes и префлайт OPTIONS.
5. Проверить, что сетка совпадает с эталоном: 14 занятых ячеек, objective: 53.0.
4. Желательные улучшения «на потом»
Они не блокируют демо, но зафиксированы в decisions.md как известные ограничения:
- Схема слишком либеральная. Отсутствующий capacity или индекс конфликта вне диапазона может дать 500 вместо 422; отрицательные значения не проверяются. Как делать правильно: сначала поправить contracts/decisions.md и примеры, затем schemas.py (Pydantic ge=0, отдельная модель для capacity, валидация пар конфликтов), потом перегенерировать OpenAPI (uv run python scripts/export_openapi.py) и типы (npm run generate:types), добавить тесты.
- 400 Infeasible model сейчас не вызывается solver'ом. Неразрешимая модель приходит как 200 со статусом PuLP и пустыми variables/schedule. Это надо либо оставить как есть и не показывать как ошибку в UI, либо менять контракт и solver вместе.
- Мёртвый код в solver.py: строки с weights и subsequent_scope читаются из данных, но TaskInput эти поля отбрасывает. Контракт говорит, что всегда действует day и веса фиксированы, — можно просто убрать эти чтения для ясности.
- Эталонные ответы привязаны к версии PuLP/CBC. Если решатель обновить, конкретное optimal-расписание может измениться; тесты правильно проверяют выполнимость ограничений, а не байт-в-байт.
Итог: минимальный путь к работающему демо — поднять API, указать его baseUrl и LECODES_ORIGINS, собрать форму и сетку в LeCodes по lecodes-mapping.md, прогнать 5 проверок из раздела 6. Переписывать solver или менять контракты для этого не нужно.

## Финальная проверка через телефон

Приложение собрано в LeCodes и открывается на телефоне. Для проверки ядра использован быстрый туннель `npx -y localtunnel --port 8000`:

- публичный адрес `https://lucky-corners-greet.loca.lt` работал: `GET /health` → 200, `POST /api/v1/optimize` для эталонных `single` и `pareto` → 200, preflight CORS → 200;
- в LeCodes передавался `baseUrl: 'https://lucky-corners-greet.loca.lt/api/v1'`;
- защитную страницу localtunnel нужно один раз подтвердить: в поле `IP Address` ввести IP, показанный на той же странице, и нажать `Continue`.

После проверки туннель (`localtunnel`, `cloudflared`) и локальные серверы (`8000`, `8765`) остановлены. Выданный адрес временный и больше не активен. Для повторного демо поднимите туннель заново и замените `baseUrl`; для постоянного демо нужен деплой бэкенда на HTTPS-хостинг.