from __future__ import annotations

from pathlib import Path

import gspread
from google.oauth2.service_account import Credentials
from gspread import Spreadsheet, Worksheet
from gspread.exceptions import WorksheetNotFound

from config import SCOPES, SERVICE_ACCOUNT_FILE, SPREADSHEET_ID


class GoogleSheetsError(Exception):
    """Base exception for Google Sheets operations."""


class WorksheetMissingError(GoogleSheetsError):
    """Raised when a worksheet cannot be found."""


class GoogleSheetsClient:
    def __init__(
        self,
        spreadsheet_id: str = SPREADSHEET_ID,
        service_account_file: Path = SERVICE_ACCOUNT_FILE,
    ) -> None:
        self.spreadsheet_id = spreadsheet_id
        self.service_account_file = Path(service_account_file)
        self._spreadsheet: Spreadsheet | None = None

    def connect(self) -> Spreadsheet:
        if not self.service_account_file.exists():
            raise GoogleSheetsError(
                "Файл service_account.json не найден. Укажите корректный путь в config.py."
            )
        credentials = Credentials.from_service_account_file(
            str(self.service_account_file),
            scopes=SCOPES,
        )
        client = gspread.authorize(credentials)
        self._spreadsheet = client.open_by_key(self.spreadsheet_id)
        return self._spreadsheet

    @property
    def spreadsheet(self) -> Spreadsheet:
        if self._spreadsheet is None:
            return self.connect()
        return self._spreadsheet

    def get_worksheet(self, title: str) -> Worksheet:
        try:
            return self.spreadsheet.worksheet(title)
        except WorksheetNotFound as exc:
            raise WorksheetMissingError(f"Не найден лист Google Sheets: {title}") from exc

    def read_records(self, title: str) -> list[dict[str, str]]:
        worksheet = self.get_worksheet(title)
        return worksheet.get_all_records(default_blank="")

    def clear_worksheet(self, title: str) -> None:
        worksheet = self.get_worksheet(title)
        worksheet.clear()

    def write_rows(self, title: str, rows: list[list[str]]) -> None:
        worksheet = self.get_worksheet(title)
        worksheet.clear()
        if rows:
            worksheet.update("A1", rows, value_input_option="USER_ENTERED")
