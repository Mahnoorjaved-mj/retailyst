"""Read an uploaded CSV or Excel (.xlsx) file into a table of text values."""

import csv
import io

import pandas as pd

from core.backend.datahub.limits import ALLOWED_EXTENSIONS


class FileProblem(ValueError):
    """The whole file cannot be used. The message is shown to the user."""


def file_extension(file_name: str) -> str:
    name = file_name.lower()
    for ext in ALLOWED_EXTENSIONS:
        if name.endswith(ext):
            return ext
    raise FileProblem("Only .csv and .xlsx files are supported.")


def _decode(content: bytes) -> str:
    # utf-8-sig handles UTF-8 with and without a BOM. Old Excel CSVs may be Windows-1252.
    try:
        return content.decode("utf-8-sig")
    except UnicodeDecodeError:
        return content.decode("cp1252")


def _delimiter(text: str) -> str:
    header = text.split("\n", 1)[0]
    try:
        return csv.Sniffer().sniff(header, delimiters=",;\t|").delimiter
    except csv.Error:
        return ","


def read_table(content: bytes, file_name: str, nrows: int | None = None) -> pd.DataFrame:
    """Every cell becomes text; empty cells become ''. Column names are trimmed."""
    ext = file_extension(file_name)
    if not content.strip():
        raise FileProblem("The file is empty.")
    try:
        if ext == ".csv":
            text = _decode(content)
            frame = pd.read_csv(
                io.StringIO(text),
                sep=_delimiter(text),
                dtype=str,
                keep_default_na=False,
                nrows=nrows,
                skipinitialspace=True,
            )
        else:
            frame = pd.read_excel(
                io.BytesIO(content), dtype=str, nrows=nrows, engine="openpyxl"
            ).fillna("")
    except FileProblem:
        raise
    except Exception as exc:  # pandas raises many different errors for broken files
        raise FileProblem(f"The file could not be read: {exc}") from exc

    frame.columns = [str(c).strip() for c in frame.columns]
    frame = frame.map(lambda v: v.strip() if isinstance(v, str) else v)
    frame = frame[(frame != "").any(axis=1)]  # drop fully empty rows
    if frame.columns.empty:
        raise FileProblem("The file has no header row.")
    return frame.reset_index(drop=True)
