# Инструкция: минимально работающее демо Habit Dispatcher

Цель демо: в LeCodes нажать одну кнопку, отправить готовый запрос на реальный API и показать расписание 7 дней × 3 слота. Всё лишнее (pareto, редактирование привычек, метрики) — не нужно.

Контекст текущего состояния — в [current_state.md](current_state.md). Контракты и код уже готовы; собирать нужно только запуск API и экран в LeCodes.

## Что понадобится

- Python 3.13+ и `uv` — для бэкенда.
- Проект LeCodes, куда можно загрузить TS-код как кастомный модуль.
- Адрес бэкенда, доступный из браузера с страницей LeCodes. `localhost` работает только если демо открывается на той же машине; для облачной LeCodes нужен публичный адрес (деплой или туннель вроде ngrok).

## Шаг 1. Поднять API

Из корня репозитория:

```bash
uv sync
LECODES_ORIGINS='https://lecodes.example' uv run le-codes-hackathon
```

Вместо `https://lecodes.example` подставьте точный origin страницы LeCodes — `scheme://host[:port]`, например `http://localhost:3000`. Для первой проверки можно не задавать переменную: по умолчанию разрешены все origin'ы (`*`). Origin'ы читаются при старте процесса, поэтому после изменения переменной бэкенд нужно перезапустить.

Проверка, что сервер жив:

```bash
curl http://localhost:8000/health
# {"status":"ok"}
```

Проверка расчёта на эталонном запросе:

```bash
curl -s -X POST http://localhost:8000/api/v1/optimize \
  -H 'Content-Type: application/json' \
  --data-binary @contracts/optimize.request.json
```

Ожидаемо: `200`, `"mode": "single"`, `"status": "Optimal"`, `objective: 53.0`, 14 занятых ячеек в `schedule`.

Если бэкенд на другом origin, повторите запрос с реальным адресом и заголовком `Origin: https://<origin-страницы-LeCodes>` — в ответе должен быть `Access-Control-Allow-Origin`.

## Шаг 2. Подключить модули к LeCodes

Точка входа — `frontend-kit/src/api/index.ts`, из неё экспортируются `optimize`, `ApiError`, `formatDetail`.

Вариант A: если LeCodes умеет импортировать файлы друг из друга — загрузите `frontend-kit/` и импортируйте из `src/api/index.ts`.

Вариант B: если платформа принимает один модуль — склейте файлы по порядку:

1. `src/types/api.ts`
2. `src/api/client.ts`
3. `src/mocks/index.ts`
4. `src/api/index.ts`

Для минимального демо мок не используется: в `src/api/index.ts` уже стоит `USE_MOCK = false` — запрос уходит на реальный API. Переключать не нужно. Если копируете только `frontend-kit/`, импорт JSON из `../contracts/` в моке сломается; раз демо без мока, просто не используйте `getMockResponse`.

Вызов из LeCodes:

```ts
const response = await optimize(body, {
  baseUrl: 'https://<backend-host>/api/v1',
  timeoutMs: 30_000,
});
```

`baseUrl` обязателен, если API не на том же домене, что страница LeCodes. По умолчанию клиент бьёт на относительный `/api/v1`.

## Шаг 3. Собрать минимальный экран

### 3.1. Форма

Сделайте форму, уже заполненную эталонным запросом — тогда на демо не придётся вводить данные вручную. Можно просто положить этот объект в код и показать его поля только для чтения:

```json
{
  "DailyResource": 12,
  "capacity": { "morning": 2, "noon": 1, "evening": 3 },
  "habits": [
    { "name": "плавание", "freq": 3, "dur": 2, "val": 10, "hard": 4 },
    { "name": "английский", "freq": 7, "dur": 2, "val": 3, "hard": 6 },
    { "name": "медитация", "freq": 14, "dur": 1, "val": 9, "hard": 1 }
  ],
  "OneSlotConflicts": [[0, 1], [1, 2]],
  "SubsequentSlotsConflicts": [[0, 1]],
  "mode": "single"
}
```

Источник — `contracts/optimize.request.json`. Ключевое правило: индексы в конфликтах — это позиции в массиве `habits`, а не `id`.

### 3.2. Кнопка и вызов

```ts
try {
  const response = await optimize(body, {
    baseUrl: 'https://<backend-host>/api/v1',
  });

  if (response.mode !== 'single') {
    throw new Error('В демо ожидался режим single');
  }

  const { status, objective, schedule } = response.result;
  // status — бейдж, objective — число, schedule — занятые ячейки
  renderSchedule(schedule);
  showStatus(status, objective);
} catch (error) {
  if (error instanceof ApiError) {
    showError(error.message + (error.detailText ? `\n${error.detailText}` : ''));
  } else {
    throw error;
  }
}
```

На время запроса покажите «Считаем…», после ответа — статус и цель.

### 3.3. Сетка 7 × 3

Ответ содержит **только занятые** ячейки, поэтому сначала создайте 21 пустую ячейку, потом заполните её из `schedule`. Порядок в `schedule` — «привычка → слот», а не по дням, поэтому сопоставление делаем по ключу `day + slot`.

```ts
const slotNames = ['morning', 'noon', 'evening'] as const;

const cells = Array.from({ length: 7 }, (_, day) =>
  slotNames.map((slot) => ({ day, slot, habit: '' })),
);

for (const item of schedule) {
  const slotIndex = slotNames.indexOf(item.slot);
  cells[item.day][slotIndex].habit = item.habit;
}
```

Подписи слотов на русском: `morning` — утро, `noon` — день, `evening` — вечер. Дни можно подписать `День 1` … `День 7` (в API дни нумеруются `0..6`).

Если `status !== 'Optimal'`, `schedule` будет `[]`, `variables` — `{}`. Это не ошибка клиента: покажите «Расписание не найдено» и статус из ответа.

## Шаг 4. Что проверить перед показом

- [ ] `GET /health` → `{"status":"ok"}`.
- [ ] `POST /api/v1/optimize` с эталонным запросом → `200`, `status: "Optimal"`, `objective: 53.0`, 14 занятых ячеек.
- [ ] В UI отображаются все 7 дней и 3 слота; пустые ячейки есть, лишние строки из `variables` не показываются.
- [ ] Клик по кнопке меняет состояние «Считаем…» → результат; сетевая ошибка показывает сообщение, а не пустой экран.
- [ ] CORS: реальный запрос из браузера LeCodes проходит; при необходимости префлайт `OPTIONS /api/v1/optimize` возвращает `200`.
- [ ] `uv run pytest -q` — 6 тестов зелёные.
- [ ] `npm run typecheck` в `frontend-kit/` — зелёный. В текущей WSL-оболочке `npm` виндовый и падает из-за UNC-пути; проверьте напрямую:

```bash
cd frontend-kit
"/mnt/c/Program Files/nodejs/node.exe" node_modules/typescript/bin/tsc --noEmit -p tsconfig.json
```

## Если что-то не работает

| Симптом | Причина | Что сделать |
|---|---|---|
| `CORS error` в консоли браузера | В `LECODES_ORIGINS` не попал точный origin страницы | Добавить его в переменную и перезапустить API |
| `Failed to fetch` | Неверный `baseUrl` или бэкенд недоступен из сети браузера | Проверить `curl`, сделать адрес публичным, передать абсолютный `baseUrl` |
| `422` с `{error, detail}` | Невалидный запрос | Показать `error.detailText`; сверить тело с `contracts/optimize.request.json` |
| `200`, но сетка пустая | Статус решателя не `Optimal` или пришла неверная структура | Показать `status`; проверить, что читаете `response.result`, а не `response` целиком |
| В демо данные не совпадают с эталоном | Другая версия PuLP/CBC или не тот запрос | Сверить ограничения и тело запроса: в тестах проверяются ограничения, а не байт-в-байт расписание |

## Что НЕ нужно для минимального демо

- Не нужно писать React-компоненты в репозитории — по правилам проекта поставляются TS-модули и маппинг полей.
- Не нужно переписывать solver или менять `contracts/decisions.md`.
- Не нужно подключать `pareto`: это расширение — пять решений вместо одного.
- Не нужно включать `USE_MOCK = true`: мок нужен только чтобы показать загрузку без бэкенда.
- Не нужно удалять или править `state/current_state.md` — это описание текущего состояния.

## Полезные файлы

- `contracts/optimize.request.json` — готовое тело запроса.
- `contracts/optimize.response.json` — эталон ответа для сверки.
- `frontend-kit/lecodes-mapping.md` — маппинг полей, разделы 2–5; раздел 6 — полный чек-лист.
- `contracts/decisions.md` — семантика полей и ограничений, если возникнет спор «так ли это должно быть».
