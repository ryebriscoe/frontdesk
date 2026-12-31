"""Reads a CSV file into rows, or says why the whole file cannot be used."""

import csv
import io
from dataclasses import dataclass

from app.errors import AppError

MAX_BYTES = 1_000_000
MAX_ROWS = 2_000

COLUMNS = {
    "customers": ("name", "email", "phone"),
    "bookings": (
        "booking_id",
        "customer_contact",
        "court",
        "date",
        "start",
        "end",
        "label",
    ),
}


@dataclass(frozen=True)
class Row:
    number: int  # as a spreadsheet shows it: the header is row 1
    cells: dict[str, str]  # exactly as they arrived
    shifted: bool  # more cells than columns, so none can be trusted

    def get(self, column: str) -> str:
        return self.cells[column].strip()


def too_big() -> AppError:
    return AppError(
        413,
        "file_too_big",
        "Files can be up to 1 MB and 2,000 rows.",
        "Split the file and load each part.",
    )


def _unusable(message: str, next_step: str) -> AppError:
    return AppError(422, "file_not_usable", message, next_step)


def parse_csv(kind: str, raw: bytes) -> list[Row]:
    if len(raw) > MAX_BYTES:
        raise too_big()
    not_text = _unusable(
        "This file is not plain CSV text.", 'Save it as "CSV UTF-8" and load it again.'
    )
    try:
        text = raw.decode("utf-8-sig")
        lines = list(csv.reader(io.StringIO(text, newline="")))
    except (UnicodeDecodeError, csv.Error):
        raise not_text from None
    if "\x00" in text:
        raise not_text
    if not lines:
        raise _unusable("This file is empty.", "Check you picked the right file.")

    header = [name.strip().lower() for name in lines[0]]
    wanted = COLUMNS[kind]
    for column in wanted:
        if column not in header:
            raise _unusable(
                f"This file is missing a column: {column}.", "Add the column and load it again."
            )
        if header.count(column) > 1:
            raise _unusable(
                f"This file has two columns called {column}.", "Remove one and load it again."
            )

    rows = [
        _row(number, cells, header, wanted)
        for number, cells in enumerate(lines[1:], start=2)
        if any(cell.strip() for cell in cells)
    ]
    if len(rows) > MAX_ROWS:
        raise too_big()
    return rows


def _row(number: int, cells: list[str], header: list[str], wanted: tuple[str, ...]) -> Row:
    padded = cells + [""] * (len(header) - len(cells))
    return Row(
        number=number,
        cells={column: padded[header.index(column)] for column in wanted},
        shifted=any(cell.strip() for cell in cells[len(header) :]),
    )
