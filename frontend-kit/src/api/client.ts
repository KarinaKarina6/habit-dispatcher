import type { OptimizeResponse, TaskInput, ValidationIssue } from '../types/api';

export const DEFAULT_BASE_URL = '/api/v1';
export const DEFAULT_TIMEOUT_MS = 30_000;

export interface OptimizeOptions {
  /** Базовый путь API, например `https://backend.example/api/v1`. */
  baseUrl?: string;
  /** `0` отключает таймаут. */
  timeoutMs?: number;
  signal?: AbortSignal;
}

export interface ApiErrorOptions {
  status: number;
  error?: string;
  detail?: string | ValidationIssue[];
  isAbortError?: boolean;
  isNetworkError?: boolean;
  cause?: unknown;
}

export class ApiError extends Error {
  readonly status: number;
  readonly error: string | undefined;
  readonly detail: string | ValidationIssue[] | undefined;
  readonly isAbortError: boolean;
  readonly isNetworkError: boolean;
  /** Исходная ошибка fetch, сохранённая отдельно: lib ES2020 не поддерживает `cause` в Error. */
  readonly cause: unknown;

  constructor(message: string, options: ApiErrorOptions) {
    super(message);
    this.name = 'ApiError';
    this.status = options.status;
    this.error = options.error;
    this.detail = options.detail;
    this.isAbortError = options.isAbortError ?? false;
    this.isNetworkError = options.isNetworkError ?? false;
    this.cause = options.cause;
  }

  /** Многострочный текст деталей: `habits.0.freq: Input should be a valid integer`. */
  get detailText(): string {
    return formatDetail(this.detail);
  }
}

export function formatDetail(detail: string | ValidationIssue[] | undefined): string {
  if (detail === undefined) return '';
  if (typeof detail === 'string') return detail;
  return detail.map((issue) => `${issue.loc.join('.')}: ${issue.msg}`).join('\n');
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value);
}

function isValidationIssue(value: unknown): value is ValidationIssue {
  return (
    isRecord(value) &&
    Array.isArray(value.loc) &&
    typeof value.msg === 'string' &&
    typeof value.type === 'string'
  );
}

function parseDetail(value: unknown): string | ValidationIssue[] | undefined {
  if (typeof value === 'string') return value;
  if (Array.isArray(value)) return value.filter(isValidationIssue);
  return undefined;
}

function parseErrorBody(body: unknown): { message: string; detail: string | ValidationIssue[] | undefined } {
  if (!isRecord(body)) return { message: '', detail: undefined };
  const message = typeof body.error === 'string' ? body.error : '';
  return { message, detail: parseDetail(body.detail) };
}

async function fetchWithTimeout(
  url: string,
  init: RequestInit,
  timeoutMs: number,
  signal?: AbortSignal,
): Promise<Response> {
  const controller = new AbortController();
  let timedOut = false;

  const forwardAbort = (): void => controller.abort();
  if (signal?.aborted) {
    controller.abort();
  } else if (signal) {
    signal.addEventListener('abort', forwardAbort, { once: true });
  }

  let timer: ReturnType<typeof setTimeout> | undefined;
  if (timeoutMs > 0) {
    timer = setTimeout(() => {
      timedOut = true;
      controller.abort();
    }, timeoutMs);
  }

  try {
    return await fetch(url, { ...init, signal: controller.signal });
  } catch (cause: unknown) {
    if (controller.signal.aborted) {
      throw new ApiError(
        timedOut ? `Таймаут запроса (${timeoutMs} мс)` : 'Запрос отменён',
        { status: 0, isAbortError: true, cause },
      );
    }
    throw new ApiError('Сетевая ошибка', { status: 0, isNetworkError: true, cause });
  } finally {
    if (timer !== undefined) clearTimeout(timer);
    signal?.removeEventListener('abort', forwardAbort);
  }
}

function endpointUrl(baseUrl: string): string {
  const normalized = baseUrl.replace(/\/+$/, '');
  return normalized.endsWith('/optimize') ? normalized : `${normalized}/optimize`;
}

/** Реальный POST /api/v1/optimize. Ошибки всегда приходят как ApiError. */
export async function postOptimize(
  body: TaskInput,
  options: OptimizeOptions = {},
): Promise<OptimizeResponse> {
  const { baseUrl = DEFAULT_BASE_URL, timeoutMs = DEFAULT_TIMEOUT_MS, signal } = options;
  const response = await fetchWithTimeout(
    endpointUrl(baseUrl),
    {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    },
    timeoutMs,
    signal,
  );

  if (!response.ok) {
    let parsed: ReturnType<typeof parseErrorBody> = { message: '', detail: undefined };
    try {
      parsed = parseErrorBody(await response.json());
    } catch {
      // Тело ответа может быть пустым или не JSON — это не теряет статус ошибки.
    }
    const message = parsed.message || `HTTP ${response.status}`;
    throw new ApiError(message, {
      status: response.status,
      error: parsed.message || undefined,
      detail: parsed.detail,
    });
  }

  return (await response.json()) as OptimizeResponse;
}
