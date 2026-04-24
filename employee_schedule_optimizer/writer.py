from __future__ import annotations

from models import ScheduleResult


def build_schedule_sheet_rows(result: ScheduleResult) -> list[list[str]]:
    rows: list[list[str]] = [["Дата", "День недели", "Сотрудник", "Смена", "Комментарий"]]
    for item in result.rows:
        rows.append(
            [
                item.date.isoformat(),
                item.day_of_week,
                item.employee_name,
                item.shift_name,
                item.comment,
            ]
        )
    return rows


def build_schedule_table_rows(result: ScheduleResult) -> list[list[str]]:
    if not result.table_headers:
        return []
    return [result.table_headers, *result.table_rows]
