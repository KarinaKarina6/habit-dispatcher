# План

- [x] Восстановить frontend-kit: `package.json`, `src/api/index.ts`, `src/api/client.ts`, `src/types/api.ts`, `src/mocks/index.ts`, `scripts/generate-types.mjs` и `tsconfig.json` созданы; `npm run typecheck` проходит.
- [x] Сгенерировать типы из `contracts/openapi.json` вместо ручного ведения (`npm run generate:types`, `src/types/api.ts` помечен как сгенерированный).
- [x] Переключить `USE_MOCK = false` и подключить реальный API в LeCodes: `POST /api/v1/optimize` отвечает 200 для обоих примеров, CORS с заголовком `Origin` и префлайт `OPTIONS` проверены.
- [x] Согласовать схему ошибки 422: экспортер применяет `contracts/openapi-overlay.json`, OpenAPI описывает реальный `{error, detail}` (`contracts/decisions.md`, п. 6).
- [x] Обновить чеклист в `README.md`, прогнать `npm run typecheck` и `uv run pytest` (6 тестов).
