# AGENTS.md

## Назначение репозитория

Контрактный хаб проекта «Habit Dispatcher». Здесь живут эталонные примеры API, зафиксированная семантика полей и TypeScript-модули для внешней low-code платформы LeCodes. Бэкенд на FastAPI + OR-Tools CP-SAT реализуется отдельно по этим же контрактам.

## Карта каталогов

- `contracts/` — единственный источник истины по формату данных:
  - `optimize.request.json`, `optimize.response.json` — эталонные примеры;
  - `decisions.md` — согласованные правила, обязательные для бэкенда и фронтенда;
  - `openapi.json` — появится после реализации бэкенда.
- `frontend-kit/` — модули, импортируемые в LeCodes: типы, fetch-клиент, мок, проверка примеров, инструкция по маппингу полей.
- `src/le_codes_hackathon/` — Python-пакет бэкенда. В frontend-задачах не изменять.
- `pyproject.toml` — конфигурация uv для бэкенда. В frontend-задачах не изменять.

## Правила работы

1. Frontend-задачи не меняют `src/le_codes_hackathon/` и `pyproject.toml`.
2. Изменение формата данных сначала вносится в `contracts/decisions.md` и примеры, и только затем в типы и клиент.
3. `frontend-kit/src/types/api.ts` пока ведётся вручную. После появления `contracts/openapi.json` типы перегенерируются из OpenAPI, diff коммитится вместе с обновлённым контрактом.
4. Мок берётся импортом из `contracts/optimize.response.json`, а не копируется руками.
5. LeCodes — внешняя low-code платформа с поддержкой TS/JS: поставляем модули и таблицу маппинга, а не React-компоненты.
6. Тексты интерфейса — на русском языке, идентификаторы в коде — на английском.
7. После любого изменения в `frontend-kit/` запускать `npm run typecheck`.
8. Примеры в `contracts/` должны оставаться самосогласованными: метрики пересчитываются по правилам из `decisions.md`.

## Команды

```bash
cd frontend-kit
npm ci
npm run typecheck
```

## Интерфейс с бэкендом

Бэкенд обязан реализовать `POST /api/v1/optimize`, вернуть ошибки в формате `{ "error": string, "detail": string | ValidationIssue[] }`, разрешить CORS для origin платформы LeCodes и передать сгенерированный `contracts/openapi.json`. Полный список требований — в `contracts/decisions.md`.
