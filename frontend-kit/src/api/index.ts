import { getMockResponse } from '../mocks/index';
import type { OptimizeResponse, TaskInput } from '../types/api';
import { postOptimize } from './client';
import type { OptimizeOptions } from './client';

// Для работы без бэкенда замените false на true.
export const USE_MOCK = false;

export interface OptimizeCallOptions extends OptimizeOptions {
  /** Задержка мок-ответа, нужна для проверки состояния загрузки. */
  delayMs?: number;
}

/** Точка входа для LeCodes: `optimize(body, options)`. */
export async function optimize(
  body: TaskInput,
  options: OptimizeCallOptions = {},
): Promise<OptimizeResponse> {
  if (USE_MOCK) {
    if (options.delayMs && options.delayMs > 0) {
      await new Promise<void>((resolve) => setTimeout(resolve, options.delayMs));
    }
    return getMockResponse(body.mode);
  }
  return postOptimize(body, options);
}

export {
  ApiError,
  formatDetail,
  postOptimize,
  DEFAULT_BASE_URL,
  DEFAULT_TIMEOUT_MS,
} from './client';
export type { OptimizeOptions } from './client';
export type * from '../types/api';
