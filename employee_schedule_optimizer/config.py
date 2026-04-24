from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent

SPREADSHEET_ID = "YOUR_GOOGLE_SHEETS_SPREADSHEET_ID"
SERVICE_ACCOUNT_FILE = BASE_DIR / "service_account.json"

SHEET_EMPLOYEES = "Сотрудники"
SHEET_SHIFTS = "Смены"
SHEET_AVAILABILITY = "Недоступность"
SHEET_SETTINGS = "Настройки"
SHEET_SCHEDULE = "График"
SHEET_SCHEDULE_TABLE = "График_таблица"

RESULT_HEADERS = ["Дата", "День недели", "Сотрудник", "Смена", "Комментарий"]

SHEETS = {
    "employees": SHEET_EMPLOYEES,
    "shifts": SHEET_SHIFTS,
    "availability": SHEET_AVAILABILITY,
    "settings": SHEET_SETTINGS,
    "schedule": SHEET_SCHEDULE,
    "schedule_table": SHEET_SCHEDULE_TABLE,
}

SCOPES = [
    "https://www.googleapis.com/auth/spreadsheets",
    "https://www.googleapis.com/auth/drive.readonly",
]
