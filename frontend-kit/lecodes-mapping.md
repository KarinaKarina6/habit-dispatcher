# Интеграция frontend-kit с LeCodes

LeCodes — внешняя low-code платформа. В репозитории лежат обычные TS/JS-модули, которые нужно загрузить в платформу как кастомный код и вызвать из визуальных блоков.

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

Переключатель режима находится в `src/api/index.ts` — оставьте **одну** строку:

```ts
export const USE_MOCK = true;  // без бэкенда
// export const USE_MOCK = false; // POST /api/v1/optimize
```

Если платформа не поддерживает относительные импорты между файлами, загрузите содержимое `src/types/api.ts`, `src/api/client.ts`, `src/mocks/index.ts`, `src/api/index.ts` как один модуль в порядке перечисления. Мок дополнительно импортирует `../../../contracts/optimize.response.json`: перед загрузкой в LeCodes нужно либо встроить этот JSON прямо в модуль, либо загрузить его как отдельный JSON-ресурс по тому же пути.

> Важно: `contracts/` лежит вне `frontend-kit/`. При копировании только каталога `frontend-kit` импорт JSON сломается.

## 2. Настройка REST-блока (для `USE_MOCK = false`)

| Параметр | Значение |
|---|---|
| Method | `POST` |
| URL | `<BACKEND_ORIGIN>/api/v1/optimize` |
| Content-Type | `application/json` |
| Body | результат сборки `OptimizeRequest` (см. ниже) |
| Timeout | 30 s (значение по умолчанию в клиенте) |
| CORS | бэкенд обязан разрешить origin страницы LeCodes |

Если бэкенд размещён не на том же origin, что страница LeCodes, клиенту нужно передать абсолютный базовый путь — относительного `/api/v1` по умолчанию недостаточно:

```ts
const result = await optimize(body, {
  baseUrl: '<BACKEND_ORIGIN>/api/v1',
  timeoutMs: 30_000,
  signal,
});
```

`timeoutMs: 0` отключает таймаут. Для отмены запроса передавайте `AbortSignal` в `optimize(body, { signal })`; и отмена, и таймаут приходят как `ApiError` с `isAbortError === true`.

## 3. Маппинг формы → `OptimizeRequest`

| Блок/поле LeCodes | Поле JSON | Примечание |
|---|---|---|
| Дней в неделе | `settings.days_per_week` | по умолчанию 7 |
| Слотов в день | `settings.slots_per_day` | по умолчанию 3 |
| Названия слотов | `settings.slot_names[]` | длина = `slots_per_day`, названия уникальны |
| Часы начала слотов | `settings.slot_start_hours[]` | длина = `slots_per_day`, целые `0..23`, возрастают |
| Список привычек | `habits[]` | id уникален |
| Название привычки | `habits[].name` | отображается в сетке |
| Длительность | `habits[].duration_slots` | целое число слотов |
| Частота | `habits[].frequency` | раз в неделю |
| Ценность | `habits[].value` | 1–10 |
| Энергия | `habits[].energy` | `low`, `med`, `high` |
| Разрешённые слоты | `habits[].time_pref[]` | жёстко, не «пожелание» |
| Закреплена | `habits[].fixed` | все повторения обязательны |
| Запрещённые пары | `constraints.mutual_exclusions[]` | `[idA, idB]` |
| Порядок | `constraints.dependencies[]` | `{ after, before }`: `after` — предшественник, строго раньше `before` в тот же день |
| Минимальный зазор | `constraints.min_gap_hours[]` | `{ habit_a, habit_b, min_hours }` |

Готовый эталон запроса: `contracts/optimize.request.json`.

Дополнительные правила из `contracts/decisions.md`:

- `duration_slots > 1` занимает подряд идущие слоты одного дня; все они должны быть в `time_pref`, и привычка появляется во всех этих ячейках сетки.
- Поле `after` в зависимости — это **предшественник**, хотя название читается наоборот. В `{ after: "meditation", before: "run" }` медитация идёт раньше пробежки.
- `fixed: true` делает все повторения обязательными; конфликт обязательных выполнений приходит как HTTP 400, а не как `unfitted_habits`.

## 4. Маппинг ответа → UI

| Поле ответа | Компонент LeCodes |
|---|---|
| `status` | бейдж статуса: optimal / feasible (`infeasible` зарезервирован, в 200 не приходит) |
| `metrics.total_value_achieved` | карточка «Набрано» |
| `metrics.total_value_possible` | карточка «Максимум» |
| `metrics.coverage_percentage` | прогресс-бар, 1 знак после запятой |
| `metrics.penalty_score` | карточка «Штрафы» |
| `schedule[]` | сетка `days × slots`; сортировка по `day`, затем `slot_index` |
| `schedule[].slot_name` | подпись столбца/ряда |
| `schedule[].habits[]` | чипы привычек в ячейке; пустой массив = пустая ячейка |
| `unfitted_habits[].missing_occurrences` | счётчик непоместившихся выполнений |
| `unfitted_habits[].reason_code` | скрытый/служебный код для аналитики: `FIXED_CONFLICT`, `TIME_PREF_CONFLICT`, `DEPENDENCY_TIME_PREF_CONFLICT`, `MUTUAL_EXCLUSION`, `MIN_GAP_VIOLATION`, `FREQUENCY_EXCEEDS_GRID`, `NO_AVAILABLE_SLOT` |
| `unfitted_habits[].reason` | текст объяснения |
| `unfitted_habits[].suggested_fix` | текст подсказки |
| `unfitted_habits[].conflicting_with` | подсветка конфликтующих привычек в форме |

Ответ всегда содержит полную сетку, даже если все ячейки пусты. Не фильтруйте `schedule` по непустоте перед рендером. При `duration_slots > 1` одна и та же привычка приходит в нескольких соседних ячейках — это одно выполнение, а не несколько.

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
      showValidationErrors(error.detailText);      // массив loc/msg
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

`formatDetail` уже превращает массив `ValidationIssue[]` в многострочный текст вида `habits.0.frequency: must be >= 1`.

## 6. Проверка перед подключением API

1. `USE_MOCK = true`, задержка `optimize(body, { delayMs: 600 })` — проверяется состояние загрузки.
2. Сравнить отрисованную сетку с `contracts/optimize.response.json`: 7 дней × 3 слота = 21 ячейка, пробежка в `unfitted_habits`.
3. Переключить `USE_MOCK = false` и отправить `contracts/optimize.request.json` на реальный бэкенд.
4. Проверить сценарии `422`, `400` и сетевого сбоя (можно временно указать неверный `baseUrl`).
