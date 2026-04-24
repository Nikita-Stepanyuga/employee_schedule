from __future__ import annotations

from collections import defaultdict
from datetime import date, timedelta

from ortools.sat.python import cp_model

from models import Availability, Employee, ScheduleResult, ScheduleRow, ScheduleSettings, Shift


WEEKDAY_NAMES = {
    0: "Понедельник",
    1: "Вторник",
    2: "Среда",
    3: "Четверг",
    4: "Пятница",
    5: "Суббота",
    6: "Воскресенье",
}


class ScheduleOptimizer:
    def __init__(
        self,
        employees: list[Employee],
        shifts: list[Shift],
        availability: list[Availability],
        settings: ScheduleSettings,
    ) -> None:
        self.employees = employees
        self.shifts = shifts
        self.availability = availability
        self.settings = settings
        self.working_shifts = [shift for shift in shifts if shift.is_working_shift]
        self.dates = self._build_dates()
        self.availability_map = {
            (item.employee_id, item.date): item for item in availability
        }
        self.shift_by_code = {shift.code: shift for shift in shifts}
        self.day_shift_codes = [
            shift.code
            for shift in self.working_shifts
            if "day" in shift.code.lower() or "день" in shift.name.lower()
        ]
        self.night_shift_codes = [
            shift.code
            for shift in self.working_shifts
            if "night" in shift.code.lower() or "ноч" in shift.name.lower()
        ]

    def solve(self) -> ScheduleResult:
        if not self.working_shifts:
            return ScheduleResult(
                success=False,
                message="Список рабочих смен пуст. Добавьте хотя бы одну рабочую смену.",
            )

        model = cp_model.CpModel()
        assignments: dict[tuple[int, date, str], cp_model.IntVar] = {}

        for employee in self.employees:
            for current_date in self.dates:
                for shift in self.working_shifts:
                    assignments[(employee.id, current_date, shift.code)] = model.NewBoolVar(
                        f"assign_e{employee.id}_{current_date.isoformat()}_{shift.code}"
                    )

        for current_date in self.dates:
            for shift in self.working_shifts:
                model.Add(
                    sum(
                        assignments[(employee.id, current_date, shift.code)]
                        for employee in self.employees
                    )
                    == shift.required_employees
                )

        for employee in self.employees:
            for current_date in self.dates:
                model.Add(
                    sum(
                        assignments[(employee.id, current_date, shift.code)]
                        for shift in self.working_shifts
                    )
                    <= 1
                )

        for employee in self.employees:
            for current_date in self.dates:
                for shift in self.working_shifts:
                    variable = assignments[(employee.id, current_date, shift.code)]

                    if not employee.is_active:
                        model.Add(variable == 0)

                    if shift.code in self.day_shift_codes and not employee.can_work_day:
                        model.Add(variable == 0)

                    if shift.code in self.night_shift_codes and not employee.can_work_night:
                        model.Add(variable == 0)

                    availability = self.availability_map.get((employee.id, current_date))
                    if availability is not None and not availability.can_work:
                        model.Add(variable == 0)

        rest_days = max(self.settings.min_rest_after_night, 1)
        for employee in self.employees:
            for current_date in self.dates:
                for night_code in self.night_shift_codes:
                    night_var = assignments[(employee.id, current_date, night_code)]
                    for offset in range(1, rest_days + 1):
                        rest_date = current_date + timedelta(days=offset)
                        if rest_date not in self.dates:
                            continue
                        for shift in self.working_shifts:
                            model.Add(
                                assignments[(employee.id, rest_date, shift.code)] == 0
                            ).OnlyEnforceIf(night_var)

        weekly_dates = self._group_dates_by_week()
        for employee in self.employees:
            for week_dates in weekly_dates.values():
                model.Add(
                    sum(
                        assignments[(employee.id, current_date, shift.code)]
                        for current_date in week_dates
                        for shift in self.working_shifts
                    )
                    <= employee.max_shifts_per_week
                )
                model.Add(
                    sum(
                        assignments[(employee.id, current_date, shift.code)]
                        for current_date in week_dates
                        for shift in self.working_shifts
                        if shift.code in self.night_shift_codes
                    )
                    <= employee.max_night_shifts_per_week
                )

        objective_terms: list[cp_model.LinearExprT] = []
        total_work_vars: dict[int, cp_model.IntVar] = {}
        total_night_vars: dict[int, cp_model.IntVar] = {}
        active_employees = [employee for employee in self.employees if employee.is_active]

        if active_employees:
            max_total = len(self.dates) * max(1, len(self.working_shifts))
            max_nights = len(self.dates) * max(1, len(self.night_shift_codes))

            for employee in active_employees:
                total_work = model.NewIntVar(0, max_total, f"total_work_{employee.id}")
                total_night = model.NewIntVar(0, max_nights, f"total_night_{employee.id}")
                model.Add(
                    total_work
                    == sum(
                        assignments[(employee.id, current_date, shift.code)]
                        for current_date in self.dates
                        for shift in self.working_shifts
                    )
                )
                model.Add(
                    total_night
                    == sum(
                        assignments[(employee.id, current_date, shift.code)]
                        for current_date in self.dates
                        for shift in self.working_shifts
                        if shift.code in self.night_shift_codes
                    )
                )
                total_work_vars[employee.id] = total_work
                total_night_vars[employee.id] = total_night

            if self.settings.balance_workload and total_work_vars:
                max_work = model.NewIntVar(0, max_total, "max_work")
                min_work = model.NewIntVar(0, max_total, "min_work")
                model.AddMaxEquality(max_work, list(total_work_vars.values()))
                model.AddMinEquality(min_work, list(total_work_vars.values()))
                objective_terms.append(max_work - min_work)

                if total_night_vars and self.night_shift_codes:
                    max_night = model.NewIntVar(0, max_nights, "max_night")
                    min_night = model.NewIntVar(0, max_nights, "min_night")
                    model.AddMaxEquality(max_night, list(total_night_vars.values()))
                    model.AddMinEquality(min_night, list(total_night_vars.values()))
                    objective_terms.append(max_night - min_night)

        if objective_terms:
            model.Minimize(sum(objective_terms))

        solver = cp_model.CpSolver()
        solver.parameters.max_time_in_seconds = 30
        solver.parameters.num_search_workers = 8
        status = solver.Solve(model)

        if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
            return ScheduleResult(
                success=False,
                message=(
                    "Не удалось построить график с текущими ограничениями. "
                    "Попробуйте ослабить ограничения или добавить сотрудников."
                ),
            )

        return self._build_result(solver, assignments)

    def _build_dates(self) -> list[date]:
        current_date = self.settings.start_date
        dates: list[date] = []
        while current_date <= self.settings.end_date:
            dates.append(current_date)
            current_date += timedelta(days=1)
        return dates

    def _group_dates_by_week(self) -> dict[tuple[int, int], list[date]]:
        grouped: dict[tuple[int, int], list[date]] = defaultdict(list)
        for current_date in self.dates:
            iso_year, iso_week, _ = current_date.isocalendar()
            grouped[(iso_year, iso_week)].append(current_date)
        return grouped

    def _build_result(
        self,
        solver: cp_model.CpSolver,
        assignments: dict[tuple[int, date, str], cp_model.IntVar],
    ) -> ScheduleResult:
        rows: list[ScheduleRow] = []
        table_headers = ["Сотрудник"] + [
            current_date.strftime("%d.%m") for current_date in self.dates
        ]
        table_rows: list[list[str]] = []

        employee_by_id = {employee.id: employee for employee in self.employees}

        for employee in self.employees:
            rendered_row = [employee.name]
            previous_shift_code = ""
            for current_date in self.dates:
                assigned_shift = None
                for shift in self.working_shifts:
                    if solver.Value(assignments[(employee.id, current_date, shift.code)]):
                        assigned_shift = shift
                        break

                shift_name = "Выходной"
                comment = ""
                if assigned_shift is not None:
                    shift_name = assigned_shift.name
                elif previous_shift_code in self.night_shift_codes:
                    shift_name = "Отсыпной"
                    comment = "После ночной смены"

                rows.append(
                    ScheduleRow(
                        date=current_date,
                        day_of_week=WEEKDAY_NAMES[current_date.weekday()],
                        employee_name=employee.name,
                        shift_name=shift_name,
                        comment=comment,
                    )
                )
                rendered_row.append(shift_name)
                previous_shift_code = assigned_shift.code if assigned_shift else ""

            table_rows.append(rendered_row)

        rows.sort(key=lambda row: (row.date, row.employee_name))

        active_count = sum(1 for employee in employee_by_id.values() if employee.is_active)
        return ScheduleResult(
            success=True,
            message=f"График успешно построен. Активных сотрудников: {active_count}.",
            rows=rows,
            table_headers=table_headers,
            table_rows=table_rows,
        )
