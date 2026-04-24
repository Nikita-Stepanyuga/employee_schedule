from __future__ import annotations

import sys

from config import (
    SHEET_AVAILABILITY,
    SHEET_EMPLOYEES,
    SHEET_SCHEDULE,
    SHEET_SCHEDULE_TABLE,
    SHEET_SETTINGS,
    SHEET_SHIFTS,
)
from google_sheets import GoogleSheetsClient, GoogleSheetsError, WorksheetMissingError
from optimizer import ScheduleOptimizer
from parser import ParseError, parse_availability, parse_employees, parse_settings, parse_shifts
from writer import build_schedule_sheet_rows, build_schedule_table_rows


def main() -> int:
    try:
        client = GoogleSheetsClient()
        employees_raw = client.read_records(SHEET_EMPLOYEES)
        shifts_raw = client.read_records(SHEET_SHIFTS)
        availability_raw = client.read_records(SHEET_AVAILABILITY)
        settings_raw = client.read_records(SHEET_SETTINGS)

        employees = parse_employees(employees_raw)
        shifts = parse_shifts(shifts_raw)
        availability = parse_availability(availability_raw)
        settings = parse_settings(settings_raw)

        if not employees:
            raise ValueError("Список сотрудников пуст. Заполните лист 'Сотрудники'.")
        if not shifts:
            raise ValueError("Список смен пуст. Заполните лист 'Смены'.")

        optimizer = ScheduleOptimizer(
            employees=employees,
            shifts=shifts,
            availability=availability,
            settings=settings,
        )
        result = optimizer.solve()

        if not result.success:
            print(result.message)
            return 1

        client.write_rows(SHEET_SCHEDULE, build_schedule_sheet_rows(result))
        client.write_rows(SHEET_SCHEDULE_TABLE, build_schedule_table_rows(result))
        print(result.message)
        return 0
    except WorksheetMissingError as exc:
        print(f"Ошибка: {exc}")
        return 1
    except ParseError as exc:
        print(f"Ошибка парсинга данных: {exc}")
        return 1
    except GoogleSheetsError as exc:
        print(f"Ошибка Google Sheets: {exc}")
        return 1
    except ValueError as exc:
        print(f"Ошибка: {exc}")
        return 1
    except Exception as exc:  # pragma: no cover
        print(f"Непредвиденная ошибка: {exc}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
