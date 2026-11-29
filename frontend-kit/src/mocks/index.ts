import paretoResponse from '../../contracts/optimize.pareto.response.json';
import singleResponse from '../../contracts/optimize.response.json';
import type { OptimizeResponse, TaskInput } from '../types/api';

export const mockOptimizeResponse = singleResponse as unknown as OptimizeResponse;
export const mockParetoOptimizeResponse = paretoResponse as unknown as OptimizeResponse;

export function getMockResponse(mode: TaskInput['mode'] = 'single'): OptimizeResponse {
  return mode === 'pareto' ? mockParetoOptimizeResponse : mockOptimizeResponse;
}
