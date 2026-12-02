"""Safe Excel writing. Any text starting with = + - @ (or tab/CR) would otherwise be stored as a
live formula by openpyxl — a member named '=HYPERLINK(...)' must never become executable."""
from openpyxl.worksheet.worksheet import Worksheet

FORMULA_START = ("=", "+", "-", "@", "\t", "\r")


def append_row(ws: Worksheet, values: list) -> None:
    ws.append(["" if v is None else v for v in values])
    for cell in ws[ws.max_row]:
        if isinstance(cell.value, str) and cell.value.startswith(FORMULA_START):
            cell.data_type = "s"  # store as plain text, never as a formula
