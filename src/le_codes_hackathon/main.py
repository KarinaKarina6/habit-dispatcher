import os
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from .schemas import TaskInput
from .solver import Solver


def _parse_cors_origins() -> list[str]:
    raw = os.getenv("LECODES_ORIGINS", "*")
    if raw.strip() == "*":
        return ["*"]
    origins = [o.strip() for o in raw.split(",") if o.strip()]
    return origins or ["*"]


app = FastAPI(title="Optimization API", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=_parse_cors_origins(),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

solver = Solver()


@app.exception_handler(RequestValidationError)
async def request_validation_error_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
    return JSONResponse(
        status_code=422,
        content={"error": "Validation error", "detail": exc.errors()},
    )


@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException) -> JSONResponse:
    if exc.status_code == 400:
        detail: Any = exc.detail if exc.detail is not None else "Bad request"
        return JSONResponse(
            status_code=400,
            content={"error": "Infeasible model", "detail": detail},
        )
    return JSONResponse(
        status_code=exc.status_code,
        content={"error": "HTTP error", "detail": exc.detail},
    )


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/api/v1/optimize")
def optimize(task: TaskInput):
    if task.mode == "single":
        res = solver.solve(task.model_dump())
    else:
        res = solver.build_pareto_front(task.model_dump())
    return {"mode": task.mode, "result": res}


def run() -> None:
    import uvicorn

    uvicorn.run(
        "le_codes_hackathon.main:app",
        host=os.getenv("HOST", "0.0.0.0"),
        port=int(os.getenv("PORT", "8000")),
        reload=False,
    )
