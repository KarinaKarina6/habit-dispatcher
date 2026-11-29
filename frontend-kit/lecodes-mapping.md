# Интеграция frontend-kit с LeCodes

LeCodes — внешняя low-code платформа. В репозитории поставляются обычные TS/JS-модули, которые загружаются в платформу как кастомный код и вызываются из визуальных блоков. Формат запроса и ответа описан в `contracts/decisions.md`.

## 1. Подключение модулей

Точка входа (после восстановления TS-модулей): `src/api/index.ts`. Из неё доступны:

```ts
import {
  optimize,       // USE_MOCK ? мок : реальный POST
  USE_MOCK,
  ApiError,
  formatDetail,
  postOptimize,   // только реальный API
} from './src/api/index';
```

Переключатель режима находится в `src/api/index.ts` — оставляется **одна** строка:

```ts
export const USE_MOCK = true;  // без бэкенда
// export const USE_MOCK = false; // POST /api/v1/optimize
```

Если платформа не поддерживает относительные импорты между файлами, загрузите содержимое `src/types/api.ts`, `src/api/client.ts`, `src/mocks/index.ts`, `src/api/index.ts` как один модуль в порядке перечисления. Мок берётся импортом из `contracts/optimize.response.json` (копировать вручную нельзя): перед загрузкой в LeCodes нужно либо встроить этот JSON в модуль, либо загрузить его как отдельный JSON-ресурс по тому же пути.

> Важно: `contracts/` лежит вне `frontend-kit/`. При копировании только каталога `frontend-kit` импорт JSON сломается.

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

## 6. Проверка перед подключением API

1. `USE_MOCK = true`, задержка `optimize(body, { delayMs: 600 })` — проверка состояния загрузки.
2. Сравнить отрисованную сетку с `contracts/optimize.response.json`: 14 занятых ячеек, пустые ячейки добавлены frontend'ом, в `objective` дробная часть допустима.
3. Отправить `contracts/optimize.pareto.request.json` — проверить 5 вариантов и порядок весов из `contracts/decisions.md`.
4. Переключить `USE_MOCK = false` и отправить `contracts/optimize.request.json` на реальный бэкенд.
5. Проверить сценарии `422`, `400` и сетевого сбоя (временно указать неверный `baseUrl`).

## 7. Известные ограничения

- В дереве сейчас нет `frontend-kit/package.json` и TS-модулей (`src/api/index.ts`, `src/types/api.ts`, `src/api/client.ts`, `src/mocks/index.ts`), поэтому `npm run typecheck` по правилу `AGENTS.md` выполнить невозможно. Таблицы выше описывают целевой контракт для восстановленных модулей.
- `frontend-kit/src/types/api.ts` не перегенерирован из `contracts/openapi.json` — это отдельный шаг после восстановления TS-модулей. Типы вручную не ведутся.
- Сгенерированный `contracts/openapi.json` пока описывает для `422` стандартную схему `HTTPValidationError`, тогда как реальный ответ имеет форму `{"error", "detail"}` (см. раздел 6 документа `contracts/decisions.md`).
