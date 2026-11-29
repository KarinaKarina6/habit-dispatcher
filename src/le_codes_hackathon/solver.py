from typing import Any

import pulp

class Solver:
    DAYS = 7
    SLOTS = ["morning", "noon", "evening"]
    N_SLOTS_PER_DAY = 3
    TOTAL = DAYS * N_SLOTS_PER_DAY
    
    @staticmethod
    def _slot_index(d: int, s: int) -> int:
        return d * Solver.N_SLOTS_PER_DAY + s

    @staticmethod
    def _capacity_for_slot(t: int, capacity: dict[str, int]) -> int:
        s = t % Solver.N_SLOTS_PER_DAY
        return int(capacity[Solver.SLOTS[s]])

    def solve(self, data: dict[str, Any], w_h=0.5, w_v=0.5) -> dict[str, Any]:
        habits = data["habits"]
        n = len(habits)
        capacity = data["capacity"]
        daily_resource = int(data["DailyResource"])
        weights = data.get("weights", {"val": 1.0, "hard": 1.0})
        w_val = float(weights.get("val", 1.0))
        w_hard = float(weights.get("hard", 1.0))
        subsequent_scope = data.get("subsequent_scope", "day")

        prob = pulp.LpProblem("habits_schedule", pulp.LpMaximize)

        x = prob.add_variable_dicts(
            "x",
            (range(n), range(Solver.TOTAL)),
            cat="Binary"
        )

        prob += pulp.lpSum(
            x[i][t] * (w_v * habits[i]["val"] - w_h * habits[i]["hard"])
            for i in range(n) for t in range(Solver.TOTAL)
        ), "objective"

        for t in range(Solver.TOTAL):
            cap = self._capacity_for_slot(t, capacity)
            prob += pulp.lpSum(x[i][t] for i in range(n)) <= cap, f"cap_t{t}"

        for d in range(Solver.DAYS):
            prob += (
                pulp.lpSum(
                    x[i][self._slot_index(d, s)] * habits[i]["hard"]
                    for i in range(n) for s in range(Solver.N_SLOTS_PER_DAY)
                ) <= daily_resource,
                f"daily_resource_d{d}",
            )

        for i in range(n):
            prob += (
                pulp.lpSum(x[i][t] for t in range(Solver.TOTAL))
                <= habits[i]["freq"], f"freq_i{i}"
            )

        for i in range(n):
            dur = int(habits[i]["dur"])
            for t in range(Solver.TOTAL):
                for k in range(1, dur + 1):
                    if t + k < Solver.TOTAL:
                        prob += (
                            x[i][t] + x[i][t + k] <= 1,
                            f"gap_i{i}_t{t}_k{k}",
                        )

        for idx, (a, b) in enumerate(data.get("OneSlotConflicts", [])):
            for t in range(Solver.TOTAL):
                prob += x[a][t] + x[b][t] <= 1, f"one_slot_{idx}_t{t}"

        for idx, (a, b) in enumerate(data.get("SubsequentSlotsConflicts", [])):
            for t in range(Solver.TOTAL):
                for (p, q) in ((a, b), (b, a)):
                    if subsequent_scope == "day":
                        if (t % Solver.N_SLOTS_PER_DAY) == (Solver.N_SLOTS_PER_DAY - 1):
                            continue
                    if t + 1 < Solver.TOTAL:
                        prob += x[p][t] + x[q][t + 1] <= 1, f"subseq_{idx}_t{t}_{p}{q}"

        stats = prob.solve()
        status = stats.status_str 

        schedule = []
        variables = {}
        if stats.status == pulp.LpSolveStatus.Optimal:
            for i in range(n):
                for t in range(Solver.TOTAL):
                    v = x[i][t].value()
                    variables[f"x_{i}_{t}"] = int(round(v)) if v is not None else 0
                    if v is not None and v > 0.5:
                        d, s = divmod(t, Solver.N_SLOTS_PER_DAY)
                        schedule.append({
                            "day": d,
                            "slot": Solver.SLOTS[s],
                            "habit": habits[i]["name"],
                        })

        return {
            "status": status,
            "objective": pulp.value(prob.objective),
            "variables": variables,
            "schedule": schedule,
        }
    
    def build_pareto_front(self, data: dict[str, Any]) -> list[dict]:
            return [
                self.solve(data, w_h=0.01, w_v=0.99),
                self.solve(data, w_h=0.2, w_v=0.3),
                self.solve(data, w_h=0.5, w_v=0.5),
                self.solve(data, w_h=0.3, w_v=0.2),
                self.solve(data, w_h=0.99, w_v=0.01),
            ]
