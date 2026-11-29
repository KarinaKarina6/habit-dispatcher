# Habit Dispatcher

Контрактный хаб для системы распределения привычек по недельной сетке. Frontend собирается во внешней low-code платформе LeCodes с помощью TS/JS-модулей из `frontend-kit/`; бэкенд на FastAPI + PuLP реализуется отдельно по тем же контрактам.

## Структура

```text
contracts/
  optimize.request.json    эталонный запрос
  optimize.response.json   эталонный ответ (мок для LeCodes)
  openapi.json             сгенерированная схема API
  openapi-overlay.json     описание реальных тел ответов поверх схемы FastAPI
  decisions.md             согласованная семантика полей
frontend-kit/              TS-модули для LeCodes
scripts/export_openapi.py  экспорт OpenAPI из FastAPI-приложения
src/le_codes_hackathon/    Python-пакет бэкенда
Dockerfile                 образ API на Python 3.13 + uv
docker-compose.yml         запуск API на порту 8000
```

Правила работы с репозиторием — в [AGENTS.md](AGENTS.md).

## Frontend-kit

Модули восстановлены, команды запускаются:

```bash
cd frontend-kit
npm ci
npm run typecheck
npm run generate:types   # перегенерация типов из contracts/openapi.json
```

Точка входа для LeCodes — `src/api/index.ts`: `optimize(body, options)`. Рабочая конфигурация использует реальный `POST /api/v1/optimize` (`USE_MOCK = false`); для проверки без бэкенда в файле временно ставится `USE_MOCK = true`.

Порядок сборки UI, маппинг полей и проверка описаны в [frontend-kit/lecodes-mapping.md](frontend-kit/lecodes-mapping.md) (разделы 6 и 7).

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

Запуск через Docker (контекст сборки — корень репозитория):

```bash
docker compose up --build
```

Образ собирается из `uv.lock`, running-пользователь — непривилегированный `appuser`; доступность проверяется через `GET /health`.

## Статус

- [x] `AGENTS.md`
- [x] эталонные JSON-примеры и `contracts/decisions.md`
- [x] `package.json` и TS-модули в `frontend-kit`; `npm run typecheck` проходит (см. `lecodes-mapping.md`, раздел 7)
- [x] `contracts/openapi.json` от бэкендера, включая согласованную форму ошибки 422
- [x] типы перегенерированы из OpenAPI (`npm run generate:types`) и подключён реальный API (`USE_MOCK = false`, URL и CORS проверены)
- [x] `uv run pytest` — 6 тестов, `POST /api/v1/optimize` и префлайт CORS отвечают `200`
