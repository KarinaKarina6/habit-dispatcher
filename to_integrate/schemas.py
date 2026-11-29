from typing import Any, Literal
from pydantic import BaseModel, Field


class Habit(BaseModel):
    name: str
    freq: int
    dur: int
    val: int
    hard: int

class TaskInput(BaseModel):
    DailyResource: int
    capacity: dict[str, int]
    habits: list[Habit]
    OneSlotConflicts: list[list[int]]
    SubsequentSlotsConflicts: list[list[int]]
    mode: Literal["single", "pareto"] = "single"

