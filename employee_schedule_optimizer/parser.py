from __future__ import annotations

from datetime import date, datetime, timedelta

from models import Availability, Employee, ScheduleSettings, Shift


PLANNING_MODES = {"day", "week", "month"}


class ParseError(ValueError):
    """Raised when Google Sheets data cannot be parsed."""


def ensure_required_columns(
    rows: list[dict[str, str]], required_columns: set[str], sheet_name: str
) -> None:
    if not rows:
        return
    available_columns = set(rows[0].keys())
    missing_columns = required_columns - available_columns
    if missing_columns:
        missing = ", ".join(sorted(missing_columns))
        raise ParseError(
            f"На листе '{sheet_name}' отсутствуют обязательные колонки: {missing}."
        )


def parse_bool(value: str, field_name: str) -> bool:
    normalized = str(value).strip().lower()
    truthy = {"true", "1", "yes", "y", "да"}
    falsy = {"false", "0", "no", "n", "нет", ""}
    if normalized in truthy:
        return True
    if normalized in falsy:
        return False
    raise ParseError(f"Некорректное булево значение в поле '{field_name}': {value!r}")


def parse_int(value: str, field_name: str) -> int:
    try:
        return int(str(value).strip())
    except (TypeError, ValueError) as exc:
        raise ParseError(f"Некорректное целое число в поле '{field_name}': {value!r}") from exc


def parse_date(value: str, field_name: str) -> date:
    try:
        return datetime.strptime(str(value).strip(), "%Y-%m-%d").date()
    except (TypeError, ValueError) as exc:
        raise ParseError(
            f"Неверный формат даты в поле '{field_name}': {value!r}. Ожидается YYYY-MM-DD."
        ) from exc


def parse_employees(rows: list[dict[str, str]]) -> list[Employee]:
    ensure_required_columns(
        rows,
        {
            "employee_id",
            "name",
            "role",
            "max_shifts_per_week",
            "max_night_shifts_per_week",
            "can_work_day",
            "can_work_night",
            "is_active",
        },
        "Сотрудники",
    )
    employees: list[Employee] = []
    for row in rows:
        if not any(str(value).strip() for value in row.values()):
            continue
        employees.append(
            Employee(
                id=parse_int(row["employee_id"], "employee_id"),
                name=str(row["name"]).strip(),
                role=str(row["role"]).strip(),
                max_shifts_per_week=parse_int(
                    row["max_shifts_per_week"], "max_shifts_per_week"
                ),
                max_night_shifts_per_week=parse_int(
                    row["max_night_shifts_per_week"], "max_night_shifts_per_week"
                ),
                can_work_day=parse_bool(row["can_work_day"], "can_work_day"),
                can_work_night=parse_bool(row["can_work_night"], "can_work_night"),
                is_active=parse_bool(row["is_active"], "is_active"),
            )
        )
    return employees


def parse_shifts(rows: list[dict[str, str]]) -> list[Shift]:
    ensure_required_columns(
        rows,
        {
            "code",
            "name",
            "start_time",
            "end_time",
            "required_employees",
            "is_working_shift",
        },
        "Смены",
    )
    shifts: list[Shift] = []
    for row in rows:
        if not any(str(value).strip() for value in row.values()):
            continue
        shifts.append(
            Shift(
                code=str(row["code"]).strip(),
                name=str(row["name"]).strip(),
                start_time=str(row["start_time"]).strip(),
                end_time=str(row["end_time"]).strip(),
                required_employees=parse_int(
                    row["required_employees"], "required_employees"
                ),
                is_working_shift=parse_bool(row["is_working_shift"], "is_working_shift"),
            )
        )
    return shifts


def parse_availability(rows: list[dict[str, str]]) -> list[Availability]:
    ensure_required_columns(
        rows,
        {"employee_id", "date", "can_work", "comment"},
        "Недоступность",
    )
    availability: list[Availability] = []
    for row in rows:
        if not any(str(value).strip() for value in row.values()):
            continue
        availability.append(
            Availability(
                employee_id=parse_int(row["employee_id"], "employee_id"),
                date=parse_date(row["date"], "date"),
                can_work=parse_bool(row["can_work"], "can_work"),
                comment=str(row.get("comment", "")).strip(),
            )
        )
    return availability


def parse_settings(rows: list[dict[str, str]]) -> ScheduleSettings:
    ensure_required_columns(rows, {"key", "value"}, "Настройки")
    settings_map: dict[str, str] = {}
    for row in rows:
        key = str(row.get("key", "")).strip()
        value = str(row.get("value", "")).strip()
        if key:
            settings_map[key] = value

    planning_mode = settings_map.get("planning_mode", "").strip().lower()
    if planning_mode not in PLANNING_MODES:
        raise ParseError(
            "Некорректный planning_mode. Допустимые значения: day, week, month."
        )

    start_date = parse_date(settings_map.get("start_date", ""), "start_date")
    end_date_raw = settings_map.get("end_date", "")
    end_date = parse_date(end_date_raw, "end_date") if end_date_raw else start_date

    if planning_mode == "day":
        end_date = start_date
    elif planning_mode == "week":
        end_date = start_date + timedelta(days=6)

    if end_date < start_date:
        raise ParseError("Дата окончания периода не может быть меньше даты начала.")

    return ScheduleSettings(
        start_date=start_date,
        end_date=end_date,
        planning_mode=planning_mode,
        min_rest_after_night=parse_int(
            settings_map.get("min_rest_after_night", "1"), "min_rest_after_night"
        ),
        balance_workload=parse_bool(
            settings_map.get("balance_workload", "TRUE"), "balance_workload"
        ),
    )
