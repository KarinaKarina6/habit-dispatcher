# Habit Dispatcher

Контрактный хаб для системы распределения привычек по недельной сетке. Frontend собирается во внешней low-code платформе LeCodes с помощью TS/JS-модулей из `frontend-kit/`; бэкенд на FastAPI + PuLP реализуется отдельно по тем же контрактам.

## Структура

```text
contracts/
  optimize.request.json    эталонный запрос
  optimize.response.json   эталонный ответ (мок для LeCodes)
  openapi.json             сгенерированная схема API
  decisions.md             согласованная семантика полей
frontend-kit/              TS-модули для LeCodes
scripts/export_openapi.py  экспорт OpenAPI из FastAPI-приложения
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

## Бэкенд

Зависимости фиксируются в `uv.lock`, требуется Python 3.13 или новее.

```bash
uv sync
```

Запуск API:

```bash
uv run uvicorn le_codes_hackathon.main:app --reload
```

или через точку входа проекта:

```bash
uv run le-codes-hackathon
```

Точка входа читает `HOST` и `PORT` (по умолчанию `0.0.0.0:8000`). Разрешённые CORS-origin'ы задаются через `LECODES_ORIGINS` списком через запятую; по умолчанию разрешены все (`*`).

Доступные эндпоинты: `GET /health` и `POST /api/v1/optimize`.

Экспорт OpenAPI в `contracts/openapi.json`:

```bash
uv run python scripts/export_openapi.py
```

Тесты:

```bash
uv run pytest
```

## Статус

- [x] `AGENTS.md`
- [x] эталонные JSON-примеры и `contracts/decisions.md`
- [x] типы, клиент, мок и проверка примеров в `frontend-kit`
- [x] `contracts/openapi.json` от бэкендера
- [ ] перегенерация типов из OpenAPI и подключение реального API в LeCodes
