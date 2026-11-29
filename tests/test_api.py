"""Интеграционные тесты API: успешные ответы, ошибки и CORS."""

import json
import os
from pathlib import Path
from typing import Any

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

os.environ["LECODES_ORIGINS"] = "*"

from le_codes_hackathon.main import app, solver  # noqa: E402

CONTRACTS = Path(__file__).resolve().parents[1] / "contracts"
SLOTS = ("morning", "noon", "evening")
TOTAL_SLOTS = 21
PARETO_WEIGHTS = ((0.01, 0.99), (0.2, 0.3), (0.5, 0.5), (0.3, 0.2), (0.99, 0.01))


def load_contract(name: str) -> dict[str, Any]:
    return json.loads((CONTRACTS / name).read_text(encoding="utf-8"))


@pytest.fixture
def client() -> TestClient:
    with TestClient(app) as test_client:
        yield test_client


def assert_valid_result(
    result: dict[str, Any],
    request: dict[str, Any],
    weights: tuple[float, float] = (0.5, 0.5),
) -> None:
    """Проверяет структуру ответа и выполнимость ограничений из контракта."""
    habits = request["habits"]
    w_h, w_v = weights

    assert result["status"] == "Optimal"
    assert set(result) == {"status", "objective", "variables", "schedule"}

    variables = result["variables"]
    expected_keys = {f"x_{i}_{t}" for i in range(len(habits)) for t in range(TOTAL_SLOTS)}
    assert set(variables) == expected_keys
    assert set(variables.values()) <= {0, 1}

    def occupied(i: int, t: int) -> bool:
        return variables[f"x_{i}_{t}"] == 1

    # Расписание должно содержать только занятые ячейки в порядке «привычка, слот».
    expected_schedule = [
        {
            "day": t // 3,
            "slot": SLOTS[t % 3],
            "habit": habits[i]["name"],
        }
        for i in range(len(habits))
        for t in range(TOTAL_SLOTS)
        if occupied(i, t)
    ]
    assert result["schedule"] == expected_schedule

    # Вместимость слота.
    for t in range(TOTAL_SLOTS):
        count = sum(occupied(i, t) for i in range(len(habits)))
        assert count <= request["capacity"][SLOTS[t % 3]]

    # Дневной лимит сложности.
    for day in range(7):
        load = sum(
            habits[i]["hard"] * occupied(i, day * 3 + s)
            for i in range(len(habits))
            for s in range(3)
        )
        assert load <= request["DailyResource"]

    # Частота и минимальный зазор dur.
    for i, habit in enumerate(habits):
        assert sum(occupied(i, t) for t in range(TOTAL_SLOTS)) <= habit["freq"]
        for t in range(TOTAL_SLOTS):
            for gap in range(1, habit["dur"] + 1):
                if t + gap < TOTAL_SLOTS:
                    assert not (occupied(i, t) and occupied(i, t + gap))

    # Конфликты в одном слоте.
    for a, b in request["OneSlotConflicts"]:
        for t in range(TOTAL_SLOTS):
            assert not (occupied(a, t) and occupied(b, t))

    # Конфликты в соседних слотах одного дня (пара неориентирована).
    for a, b in request["SubsequentSlotsConflicts"]:
        for t in range(TOTAL_SLOTS - 1):
            if t % 3 == 2:
                continue
            assert not (occupied(a, t) and occupied(b, t + 1))
            assert not (occupied(b, t) and occupied(a, t + 1))

    expected_objective = sum(
        variables[f"x_{i}_{t}"] * (w_v * habit["val"] - w_h * habit["hard"])
        for i, habit in enumerate(habits)
        for t in range(TOTAL_SLOTS)
    )
    assert result["objective"] == pytest.approx(expected_objective)


def test_health(client: TestClient) -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_single_optimize(client: TestClient) -> None:
    request = load_contract("optimize.request.json")
    response = client.post("/api/v1/optimize", json=request)

    assert response.status_code == 200
    payload = response.json()
    assert payload["mode"] == "single"
    assert_valid_result(payload["result"], request)


def test_pareto_optimize(client: TestClient) -> None:
    request = load_contract("optimize.pareto.request.json")
    response = client.post("/api/v1/optimize", json=request)

    assert response.status_code == 200
    payload = response.json()
    assert payload["mode"] == "pareto"
    assert isinstance(payload["result"], list)
    assert len(payload["result"]) == len(PARETO_WEIGHTS)
    for result, weights in zip(payload["result"], PARETO_WEIGHTS):
        assert_valid_result(result, request, weights)


def test_validation_error_format(client: TestClient) -> None:
    request = load_contract("optimize.request.json")
    request["mode"] = "unknown"

    response = client.post("/api/v1/optimize", json=request)

    assert response.status_code == 422
    body = response.json()
    assert set(body) == {"error", "detail"}
    assert body["error"] == "Validation error"
    assert isinstance(body["detail"], list)
    assert any("mode" in error["loc"] for error in body["detail"])


def test_cors_headers(client: TestClient) -> None:
    origin = "https://lecodes.example"
    response = client.get("/health", headers={"Origin": origin})

    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == origin
    assert response.headers["access-control-allow-credentials"] == "true"

    preflight = client.options(
        "/api/v1/optimize",
        headers={
            "Origin": origin,
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type",
        },
    )
    assert preflight.status_code == 200
    assert preflight.headers["access-control-allow-origin"] == origin
    assert "POST" in preflight.headers["access-control-allow-methods"]


def test_infeasible_error_handler(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    """Проверяем обработчик 400, не меняя код solver."""

    def raise_infeasible(*_args: Any, **_kwargs: Any) -> None:
        raise HTTPException(status_code=400, detail="тестовая неразрешимость")

    monkeypatch.setattr(solver, "solve", raise_infeasible)
    request = load_contract("optimize.request.json")

    response = client.post("/api/v1/optimize", json=request)

    assert response.status_code == 400
    assert response.json() == {
        "error": "Infeasible model",
        "detail": "тестовая неразрешимость",
    }
