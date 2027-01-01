"""Validate the annual financial snapshot consumed by the scenario notebook."""

import csv
from io import StringIO
from pathlib import Path

import numpy as np
import pandas as pd

AMOUNTS = ("revenue", "gross_profit", "net_income", "operating_expenses")
REQUIRED_COLUMNS = ("year", *AMOUNTS)


def _validate_csv_shape(snapshot):
    """Reject ambiguous records before pandas can infer an index or pad rows."""
    reader = csv.reader(snapshot, strict=True)
    records = (row for row in reader if row and not (len(row) == 1 and row[0].isspace()))
    try:
        header = pd.Index(next(records, []))
        duplicates = header[(header != "") & header.duplicated()].unique()
        if len(duplicates):
            raise ValueError(f"Annual snapshot duplicate columns: {', '.join(duplicates)}")

        width = len(header)
        for row in records:
            if len(row) != width:
                raise ValueError(
                    f"Annual snapshot record ending on line {reader.line_num}: "
                    f"expected {width} fields, got {len(row)}"
                )
    except csv.Error as exc:
        raise ValueError(f"Invalid annual CSV on line {reader.line_num}: {exc}") from exc


def load_annual_snapshot(path, baseline_year):
    """Return sorted annual data and one validated baseline row.

    Amounts are in USD millions. Gross profit and net income may be negative.
    """
    # Validate and parse the same small snapshot, even if a refresh replaces it.
    text = Path(path).read_bytes().decode("utf-8-sig")
    if "\x00" in text:  # The pandas C parser can silently truncate fields at NUL.
        raise ValueError("Annual snapshot contains a NUL character")
    snapshot = StringIO(text, newline="")
    _validate_csv_shape(snapshot)
    snapshot.seek(0)
    frame = pd.read_csv(snapshot)
    missing = [column for column in REQUIRED_COLUMNS if column not in frame.columns]
    if missing:
        raise ValueError(f"Annual snapshot missing columns: {', '.join(missing)}")

    if frame.empty:
        raise ValueError("Annual snapshot has no data rows")

    for column in REQUIRED_COLUMNS:
        series = frame[column]
        if (
            not pd.api.types.is_numeric_dtype(series)
            or pd.api.types.is_bool_dtype(series)
            or not np.isfinite(series).all()
        ):
            raise ValueError(f"Annual snapshot {column} must contain only finite numbers")

    years = frame["year"]
    if not (years.between(1000, 9999) & (years % 1 == 0)).all():
        raise ValueError("Annual snapshot year must contain four-digit whole years")
    if years.duplicated().any():
        raise ValueError("Annual snapshot year must be unique")
    if frame["revenue"].le(0).any():
        raise ValueError("Annual snapshot revenue must be positive")
    if frame["operating_expenses"].lt(0).any():
        raise ValueError("Annual snapshot operating_expenses must be nonnegative")

    frame = frame.sort_values("year")
    baseline = frame.loc[frame["year"] == baseline_year]
    if len(baseline) != 1:
        raise ValueError(f"Expected exactly one FY{baseline_year} baseline row")
    return frame, baseline.iloc[0]
