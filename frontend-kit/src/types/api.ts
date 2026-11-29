// Сгенерировано из contracts/openapi.json командой `npm run generate:types`.
// Не редактировать вручную: изменения сначала вносятся в контракт.

export interface ErrorResponse {
  detail: string | (ValidationIssue)[];
  error: string;
}

export interface Habit {
  dur: number;
  freq: number;
  hard: number;
  name: string;
  val: number;
}

export interface HealthResponse {
  status: "ok";
}

export type OptimizeResponse = SingleOptimizeResponse | ParetoOptimizeResponse;

export interface ParetoOptimizeResponse {
  mode: "pareto";
  result: (SolveResult)[];
}

export interface ScheduleEntry {
  day: number;
  habit: string;
  slot: "morning" | "noon" | "evening";
}

export interface SingleOptimizeResponse {
  mode: "single";
  result: SolveResult;
}

export interface SolveResult {
  objective: number | null;
  schedule: (ScheduleEntry)[];
  status: string;
  variables: {
  [key: string]: number;
};
}

export interface TaskInput {
  DailyResource: number;
  OneSlotConflicts: ((number)[])[];
  SubsequentSlotsConflicts: ((number)[])[];
  capacity: {
  [key: string]: number;
};
  habits: (Habit)[];
  mode?: "single" | "pareto";
}

export interface ValidationIssue {
  ctx?: {
  [key: string]: unknown;
};
  input?: unknown;
  loc: ((string | number))[];
  msg: string;
  type: string;
}
