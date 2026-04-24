from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date


@dataclass(slots=True)
class Employee:
    id: int
    name: str
    role: str
    max_shifts_per_week: int
    max_night_shifts_per_week: int
    can_work_day: bool
    can_work_night: bool
    is_active: bool


@dataclass(slots=True)
class Shift:
    code: str
    name: str
    start_time: str
    end_time: str
    required_employees: int
    is_working_shift: bool


@dataclass(slots=True)
class Availability:
    employee_id: int
    date: date
    can_work: bool
    comment: str = ""


@dataclass(slots=True)
class ScheduleSettings:
    start_date: date
    end_date: date
    planning_mode: str
    min_rest_after_night: int = 1
    balance_workload: bool = True


@dataclass(slots=True)
class ScheduleRow:
    date: date
    day_of_week: str
    employee_name: str
    shift_name: str
    comment: str = ""


@dataclass(slots=True)
class ScheduleResult:
    success: bool
    message: str
    rows: list[ScheduleRow] = field(default_factory=list)
    table_headers: list[str] = field(default_factory=list)
    table_rows: list[list[str]] = field(default_factory=list)
