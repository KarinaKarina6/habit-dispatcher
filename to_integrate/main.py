from fastapi import FastAPI, HTTPException
from schemas import (
    TaskInput
)
from solver import Solver

app = FastAPI(title="Optimization API", version="0.1.0")

solver = Solver()

@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/optimize")
def optimize(task: TaskInput):
    if task.mode == "single":
        res = solver.solve(task.model_dump())
    else:
        res = solver.build_pareto_front(task.model_dump())
    return {"mode": task.mode, "result": res}

