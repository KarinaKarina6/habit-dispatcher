# План интеграции оптимизатора и API из `to_integrate/`

Целевой формат API выбран по образцу `to_integrate/` (плоский запрос, ответ `{ "mode", "result" }`). Ядро оптимизатора не изменяется: `solver.py` переносится дословно, без адаптации задачи под старый контракт репозитория.

## Исходная точка

- `to_integrate/solver.py` — готовый оптимизатор на PuLP (ядро, менять нельзя).
- `to_integrate/schemas.py` — Pydantic-схема запроса (`DailyResource`, `capacity`, `habits`, `OneSlotConflicts`, `SubsequentSlotsConflicts`, `mode`).
- `to_integrate/main.py` — FastAPI с `GET /health` и `POST /optimize`, возвращает `{"mode", "result"}`.
- Текущий контракт репозитория (`contracts/decisions.md`, JSON-примеры, `lecodes-mapping.md`) описывает другой формат; его нужно привести к формату `to_integrate/`.
- В `pyproject.toml` сейчас нет зависимостей; в окружении нет `pulp`, `fastapi`, `pydantic`, `uv.lock`.
- `frontend-kit/src/` и `scripts/` сейчас пустые, `package.json` отсутствует.

## Этап 1. Перенос кода в пакет репозитория

1. `to_integrate/solver.py` → `src/le_codes_hackathon/solver.py` **дословно**, без правок:
   - не менять целевую функцию, ограничения, веса, `build_pareto_front`, вызовы PuLP;
   - не добавлять адаптеров, перепаковывающих задачу перед solver.
2. `to_integrate/schemas.py` → `src/le_codes_hackathon/schemas.py`:
   - оставить модели как есть;
   - допустима только небольшая валидация на уровне схемы (наличие ключей `morning/noon/evening` в `capacity`, неотрицательность значений, корректные индексы конфликтов), чтобы не получить `500` из solver. Логику оптимизатора это не затрагивает.
3. `to_integrate/main.py` → `src/le_codes_hackathon/main.py`, менять только инфраструктуру:
   - относительные импорты: `from .schemas import TaskInput`, `from .solver import Solver`;
   - путь `POST /optimize` → `POST /api/v1/optimize` (или router с префиксом `/api/v1`);
   - оставить `GET /health`;
   - добавить тонкую функцию `run()` для запуска через uvicorn;
   - ветвление `single`/`pareto` и вызовы solver оставить без изменений.

## Этап 2. Обвязка FastAPI

- Добавить `CORSMiddleware`. Список origin брать из env-переменной (например, `LECODES_ORIGINS`, через запятую), по умолчанию разрешить `*`.
- Добавить единый формат ошибок, которого сейчас нет в `main.py`:
  - `422` → `{"error": "Validation error", "detail": [...]}` через обработчик `RequestValidationError`;
  - `400` → `{"error": "Infeasible model", "detail": "..."}`. Solver сейчас такой случай не порождает, обработчик оставляется про запас, как требовалось в контракте.
- Не менять формат успешного ответа: `{"mode": ..., "result": ...}` для `single`, `{"mode": ..., "result": [...]}` для `pareto`.

## Этап 3. Зависимости, запуск, OpenAPI

- В `pyproject.toml` добавить: `fastapi`, `uvicorn[standard]`, `pulp` (версию зафиксировать после проверки совместимости с `add_variable_dicts` / `LpSolveStatus`), `pydantic`; в dev-зависимости — `pytest`, `httpx`.
- Обновить `[project.scripts]`: точка входа на `le_codes_hackathon.main:run` вместо текущей заглушки.
- Выполнить `uv sync`, закоммитить `uv.lock`.
- Добавить скрипт `scripts/export_openapi.py`, который берёт `app.openapi()` и пишет `contracts/openapi.json` детерминированным JSON. Это закрывает требование контракта о сгенерированном OpenAPI.
- В README добавить команды запуска, экспорта OpenAPI и тестов. Упоминание OR-Tools заменить на PuLP; в `AGENTS.md` при необходимости поправить только описание стека, не правила работы.

## Этап 4. Приведение контрактов к интегрируемому API

Так как выбран формат `to_integrate`, обновляем документы по правилу AGENTS.md «сначала контракт, затем примеры»:

1. `contracts/decisions.md` — переписать под реальное поведение интегрируемого API:
   - запрос: `DailyResource`, `capacity` с ключами `morning/noon/evening`, `habits[{name, freq, dur, val, hard}]`, `OneSlotConflicts` и `SubsequentSlotsConflicts` как пары индексов, `mode: single | pareto`;
   - сетка фиксирована: 7 дней × 3 слота (`morning`, `noon`, `evening`); часы начала слотов в API не передаются;
   - `dur` — запрет выполнений одной привычки на расстоянии `1..dur` слотов (эквивалент `min_gap_slots = dur`);
   - `SubsequentSlotsConflicts` в текущем solver проверяются только внутри дня и добавляются в обе стороны `(a,b)` и `(b,a)`, то есть пара фактически неориентирована — зафиксировать это явно, чтобы контракт не обещал упорядоченность;
   - `frequency` — верхняя граница; поле `fixed` отсутствует;
   - ответ: `status` — строка статуса PuLP (например, `"Optimal"`), `objective` — число, `variables` — `x_<index habit>_<index slot>`, `schedule` — список только занятых ячеек `{day, slot, habit}`; пустые ячейки не возвращаются;
   - `mode: pareto` возвращает 5 решений с предустановленными весами из `build_pareto_front`;
   - ошибки в формате `{error, detail}`, CORS и `POST /api/v1/optimize` остаются требованиями.
2. `contracts/optimize.request.json` и `contracts/optimize.response.json` — взять из `to_integrate/single.json` и `to_integrate/response_single.json` как основную пару примеров.
3. Добавить `contracts/optimize.pareto.request.json` / `optimize.pareto.response.json` из `pareto.json` / `response_pareto.json`, чтобы покрыть второй режим.
4. После фиксации версии PuLP перегенерировать эталонные ответы, прогнав примеры через запущенный API, и сверить их с копиями из `to_integrate/` (числа могут отличаться из-за версии решателя). Solver при этом не меняется.
5. `frontend-kit/lecodes-mapping.md` — обновить таблицы маппинга и обработки ответа под новый формат: name вместо id, индексы конфликтов, `schedule` только с занятыми ячейками, `objective`/`variables`, режимы `single`/`pareto`.
   - Оговорка: `npm run typecheck` по правилу AGENTS.md выполнить невозможно — в дереве нет `package.json` и TS-модулей. Нужно либо отдельно восстановить их, либо явно зафиксировать это как известное ограничение. Перегенерацию `frontend-kit/src/types/api.ts` из нового `contracts/openapi.json` тоже оставить отдельным шагом, так как файл сейчас отсутствует.

## Этап 5. Проверка интеграции

- `uv sync` — зависимости устанавливаются, `uv.lock` создаётся.
- `uv run python scripts/export_openapi.py` — появляется `contracts/openapi.json` с путём `/api/v1/optimize`.
- `uv run uvicorn le_codes_hackathon.main:app`:
  - `GET /health` → `{"status": "ok"}`;
  - `POST /api/v1/optimize` с `contracts/optimize.request.json` → `200`, `mode: single`, `result` с `schedule`, `variables`, `objective`;
  - `POST` с pareto-примером → `200`, `result` — массив из 5 элементов.
- Тесты на `TestClient`: успешные запросы, `422` с новым форматом ошибки, проверка CORS-заголовков, проверка обработчика `400` (без изменения solver). Тесты проверяют структуру и корректность расписания, а не конкретные числа objective, если версия PuLP не зафиксирована.
- `git status` после работ: `to_integrate/` без изменений, `src/le_codes_hackathon/solver.py` совпадает с исходником байт-в-байт.

## Что сознательно не делаем

- Не правим ядро оптимизатора и не переписываем задачу для него.
- Не добавляем адаптер под старый контракт с `settings/...`, `metrics`, `unfitted_habits` — этот формат заменяется.
- Не меняем веса, критерии, ограничения, число точек Парето и способ генерации `schedule`.
- Не редактируем файлы внутри `to_integrate/`.
