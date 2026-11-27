# Habit Dispatcher

Контрактный хаб для системы распределения привычек по недельной сетке. Frontend собирается во внешней low-code платформе LeCodes с помощью TS/JS-модулей из `frontend-kit/`; бэкенд на FastAPI + OR-Tools CP-SAT реализуется отдельно по тем же контрактам.

## Структура

```text
contracts/
  optimize.request.json    эталонный запрос
  optimize.response.json   эталонный ответ (мок для LeCodes)
  decisions.md             согласованная семантика полей
frontend-kit/              TS-модули для LeCodes
src/le_codes_hackathon/    Python-пакет бэкенда
```

Правила работы с репозиторием — в [AGENTS.md](AGENTS.md).

## Frontend-kit

```bash
cd frontend-kit
npm ci
npm run typecheck
```

Точка входа для LeCodes — `src/api/index.ts`: `optimize(body, options)`. По умолчанию включён реальный `POST /api/v1/optimize`; для работы без бэкенда в файле ставится `USE_MOCK = true`.

Порядок сборки UI и маппинг полей описаны в [frontend-kit/lecodes-mapping.md](frontend-kit/lecodes-mapping.md).

## Статус

- [x] `AGENTS.md`
- [x] эталонные JSON-примеры и `contracts/decisions.md`
- [x] типы, клиент, мок и проверка примеров в `frontend-kit`
- [ ] `contracts/openapi.json` от бэкендера
- [ ] перегенерация типов из OpenAPI и подключение реального API в LeCodes
