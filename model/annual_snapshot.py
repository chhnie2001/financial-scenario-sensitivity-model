"""Validate the annual financial snapshot consumed by the scenario notebook."""

import numpy as np
import pandas as pd

AMOUNTS = ("revenue", "gross_profit", "net_income", "operating_expenses")
REQUIRED_COLUMNS = ("year", *AMOUNTS)


def load_annual_snapshot(path, baseline_year):
    """Return sorted annual data and one validated baseline row.

    Amounts are in USD millions. Gross profit and net income may be negative.
    """
    # Read the first record as data so pandas cannot silently disambiguate
    # duplicate names (e.g., revenue -> revenue.1). Use the same CSV parser
    # and blank-line handling as the full read, preserving quoted names/BOM.
    header = pd.read_csv(
        path, header=None, nrows=1, dtype=str, keep_default_na=False
    ).iloc[0]
    duplicates = header[header.ne("") & header.duplicated()].unique()
    if len(duplicates):
        raise ValueError(
            f"Annual snapshot duplicate columns: {', '.join(duplicates)}"
        )

    frame = pd.read_csv(path)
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
