# Интеграция frontend-kit с LeCodes

LeCodes — внешняя low-code платформа. В репозитории поставляются обычные TS/JS-модули, которые загружаются в платформу как кастомный код и вызываются из визуальных блоков. Формат запроса и ответа описан в `contracts/decisions.md`.

## 1. Подключение модулей

Точка входа: `src/api/index.ts`. Из неё доступны:

```ts
import {
  optimize,       // USE_MOCK ? мок : реальный POST
  USE_MOCK,
  ApiError,
  formatDetail,
  postOptimize,   // только реальный API
} from './src/api/index';
```

Переключатель режима находится в `src/api/index.ts` — оставляется **одна** строка. Рабочая конфигурация использует реальный API:

```ts
export const USE_MOCK = false; // POST /api/v1/optimize
// export const USE_MOCK = true; // только для проверки без бэкенда
```

При `USE_MOCK = true` `optimize()` возвращает пример из `contracts/` и поддерживает `delayMs` для проверки состояния загрузки; при `false` вызов уходит на бэкенд.

Если платформа не поддерживает относительные импорты между файлами, загрузите содержимое `src/types/api.ts`, `src/api/client.ts`, `src/mocks/index.ts`, `src/api/index.ts` как один модуль в порядке перечисления. Мок берётся импортом из `contracts/optimize.response.json` и `contracts/optimize.pareto.response.json` (копировать вручную нельзя): перед загрузкой в LeCodes нужно либо встроить эти JSON в модуль, либо загрузить их как отдельные JSON-ресурсы по тем же путям.

> Важно: `contracts/` лежит вне `frontend-kit/`. При копировании только каталога `frontend-kit` импорт JSON сломается. Для typecast локально используется `src/types/contracts-json.d.ts`: TypeScript с `moduleResolution: "Bundler"` не резолвит JSON за пределами каталога проекта без объявления модуля.

## 2. Настройка REST-блока (`USE_MOCK = false`)

| Параметр | Значение |
|---|---|
| Method | `POST` |
| URL | `<BACKEND_ORIGIN>/api/v1/optimize` |
| Content-Type | `application/json` |
| Body | объект запроса из раздела 3 |
| Timeout | 30 s (значение по умолчанию в клиенте) |
| CORS | бэкенд обязан разрешить origin страницы LeCodes (`LECODES_ORIGINS`) |

Если бэкенд размещён не на том же origin, что страница LeCodes, клиенту передаётся абсолютный базовый путь — относительного `/api/v1` по умолчанию недостаточно:

```ts
const result = await optimize(body, {
  baseUrl: '<BACKEND_ORIGIN>/api/v1',
  timeoutMs: 30_000,
  signal,
});
```

`timeoutMs: 0` отключает таймаут. Для отмены запроса передавайте `AbortSignal` в `optimize(body, { signal })`; и отмена, и таймаут приходят как `ApiError` с `isAbortError === true`.

## 3. Маппинг формы → запрос

Сетка фиксирована бэкендом: 7 дней × 3 слота (`morning`, `noon`, `evening`). Часы слотов и `settings` в LeCodes не настраиваются и в запрос не попадают.

| Блок/поле LeCodes | Поле JSON | Примечание |
|---|---|---|
| Дневной ресурс | `DailyResource` | лимит суммы `hard` за один день |
| Вместимость утра | `capacity.morning` | применяется ко всем 7 утренним слотам; `0` = слот недоступен |
| Вместимость дня | `capacity.noon` | то же для слотов `noon` |
| Вместимость вечера | `capacity.evening` | то же для слотов `evening` |
| Список привычек | `habits[]` | **порядок задаёт индексы**, на которые ссылаются конфликты |
| Название привычки | `habits[].name` | подпись в `schedule`; не идентификатор |
| Частота | `habits[].freq` | верхняя граница, недобор допустим |
| Зазор между выполнениями | `habits[].dur` | выполнения той же привычки на расстоянии `1..dur` слотов запрещены; минимальная разница индексов слотов `dur + 1` |
| Ценность | `habits[].val` | целое число, входит в `objective` |
| Сложность | `habits[].hard` | целое число, входит в `DailyResource` и `objective` |
| Конфликты в одном слоте | `OneSlotConflicts[]` | пары индексов привычек `[i, j]` |
| Конфликты соседних слотов | `SubsequentSlotsConflicts[]` | пары `[i, j]`; действуют только внутри дня и в обе стороны |
| Режим | `mode` | `single` (по умолчанию) или `pareto` |

Индексы в конфликтах — нумерация элементов массива `habits`, а не `id`. Старые поля `id`, `duration_slots`, `frequency`, `min_gap_slots`, `energy`, `time_pref`, `fixed` в новом формате не отправляются: бэкенд молча игнорирует неизвестные поля, поэтому случайно отправленный старый запрос будет интерпретироваться не так, как задумывал клиент.

Готовые эталонные запросы: `contracts/optimize.request.json` (`single`) и `contracts/optimize.pareto.request.json` (`pareto`).

## 4. Маппинг ответа → UI

Ответ всегда имеет вид `{"mode": ..., "result": ...}`. При `mode: single` `result` — один объект, при `mode: pareto` — массив из 5 объектов в фиксированном порядке весов.

| Поле ответа | Компонент LeCodes |
|---|---|
| `mode` | выбор отображения: одно расписание или список из пяти вариантов |
| `result.status` | бейдж статуса: строка PuLP (`Optimal`, `Infeasible`, …); статусы в нижнем регистре больше не приходят |
| `result.objective` | карточка «Цель» (число, возможна дробная часть; `null` если решатель не вернул значение) |
| `result.variables` | служебные данные для отладки: ключи `x_<habit_index>_<flat_slot_index>`, значения `0/1`; всего `len(habits) × 21` ключей при `Optimal` |
| `result.schedule[]` | сетка 7 × 3: сначала создайте 21 пустую ячейку, затем заполните только те, что есть в массиве |
| `schedule[].day` | день `0..6` |
| `schedule[].slot` | подпись слота: `morning`, `noon` или `evening` (строка, не индекс) |
| `schedule[].habit` | подпись привычки из `habits[].name` |

`result.variables` и `result.schedule` заполняются только при `status: "Optimal"`. Для любого другого статуса это `{}` и `[]` — это не ошибка клиента.

`result.schedule` содержит **только занятые** ячейки и идёт в порядке «индекс привычки → плоский индекс слота», а не по дням. Пустые ячейки не возвращаются и должны добавляться frontend'ом. Метрик и `unfitted_habits` в ответе нет: если UI их показывает, считайте их на стороне LeCodes из `habits[].freq` и факта присутствия привычки в `schedule`.

Один индекс слота в `variables` вычисляется как `day * 3 + slotIndex`, где `slotIndex` — позиция в `['morning', 'noon', 'evening']`. При одинаковых `habits[].name` подписи в `schedule` неразличимы; для таких случаев используйте `variables`.

Эталонные ответы: `contracts/optimize.response.json` (14 занятых ячеек, `objective: 53.0`) и `contracts/optimize.pareto.response.json` (5 решений с числами занятых ячеек 19, 14, 14, 14, 0).

## 5. Обработка состояний

```ts
try {
  const result = await optimize(requestBody, {
    baseUrl: '<BACKEND_ORIGIN>/api/v1',
    signal,
  });
  renderSchedule(result);
} catch (error) {
  if (error instanceof ApiError) {
    if (error.isAbortError) {
      showCancelled(error.message);                // отмена или таймаут, статус 0
    } else if (error.isNetworkError) {
      showRetry(error.message);                    // статус 0
    } else if (error.status === 422) {
      showValidationErrors(error.detailText);      // массив loc/msg/type
    } else if (error.status === 400) {
      showInfeasible(error.message, error.detailText);
    } else {
      showGenericError(error.message);
    }
  } else {
    throw error;
  }
}
```

`formatDetail` превращает массив деталей `422` в многострочный текст вида `habits.0.freq: Input should be a valid integer`. Для `400` бэкенд возвращает `{"error": "Infeasible model", "detail": "..."}`; обработчик зарезервирован, solver такой ответ сейчас не порождает. При ошибке валидации `detail` — массив, при `400` — строка; клиент умеет оба варианта.

## 6. Проверка подключения

1. `cd frontend-kit && npm ci && npm run typecheck` — модули и типы собираются без ошибок.
2. `npm run generate:types` — типы перегенерируются из `contracts/openapi.json`; повторный запуск не меняет `src/types/api.ts`.
3. Проверка мока: временно `USE_MOCK = true`, вызов `optimize(body, { delayMs: 600 })` — состояние загрузки; сетка должна совпасть с `contracts/optimize.response.json` (14 занятых ячеек, пустые добавлены frontend'ом, `objective: 53.0`).
4. Проверка pareto: `optimize(paretoBody)` с моком — 5 вариантов в порядке весов из `contracts/decisions.md`.
5. Рабочая конфигурация `USE_MOCK = false`: отправить `contracts/optimize.request.json` и `contracts/optimize.pareto.request.json` на реальный бэкенд (`200`, `single` / 5 решений). Проверить `422`, зарезервированный `400` и сетевой сбой (временно неверный `baseUrl`).
6. CORS: запрос с заголовком `Origin: <origin страницы LeCodes>` должен вернуть `Access-Control-Allow-Origin`; префлайт `OPTIONS` — `200`.
7. Бэкенд: `uv run pytest` и `uv run python scripts/export_openapi.py` (последний должен оставить `contracts/openapi.json` без изменений).

Проверка выполнена: typecheck зелёный, `uv run pytest` — 6 тестов, оба примера и префлайт CORS отвечают `200`, `422` возвращает `{error, detail}`.

## 7. Состояние интеграции

Ранее описанные ограничения сняты:

- `package.json` и TS-модули восстановлены, `npm run typecheck` проходит по правилу `AGENTS.md`.
- `frontend-kit/src/types/api.ts` генерируется из `contracts/openapi.json` командой `npm run generate:types` и вручную не редактируется.
- `USE_MOCK = false`: подключён реальный `POST /api/v1/optimize`, URL и CORS проверены.
- Форма ошибки `422` согласована: экспортер применяет `contracts/openapi-overlay.json`, поэтому OpenAPI описывает реальный `{error, detail}` вместо стандартного `HTTPValidationError` (см. раздел 6 `contracts/decisions.md`).
