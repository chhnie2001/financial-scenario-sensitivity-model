"""Refresh AAOI's full-calendar-year financial snapshot from SEC Company Facts."""
import argparse
import csv
import json
import os
import re
import tempfile
from datetime import date
from decimal import Decimal
from pathlib import Path
from urllib.request import Request, urlopen

URL = "https://data.sec.gov/api/xbrl/companyfacts/CIK0001158114.json"
DEFAULT_OUTPUT = Path(__file__).resolve().with_name("aaoi_financials.csv")
FIRST_YEAR = 2013
SNAPSHOT_YEAR = 2025
SNAPSHOT_AS_OF = date(2026, 2, 26)
REVENUE_TAGS = ("RevenueFromContractWithCustomerExcludingAssessedTax", "SalesRevenueNet")
METRICS = {
    "revenue": REVENUE_TAGS,
    "gross_profit": ("GrossProfit",),
    "net_income": ("NetIncomeLoss",),
    "operating_expenses": ("OperatingExpenses",),
}
COLUMNS = ("year", "revenue", "gross_profit", "gross_margin", "net_income", "operating_expenses")


def get_companyfacts(user_agent):
    with urlopen(Request(URL, headers={"User-Agent": user_agent}), timeout=30) as response:
        return json.load(response)


def select_annual_fact(taxonomy, tags, year, as_of):
    """Latest eligible filing; prefer the earlier tag in tags on the same date."""
    candidates = []
    for priority, tag in enumerate(tags):
        for fact in taxonomy.get(tag, {}).get("units", {}).get("USD", []):
            if (
                fact.get("form") not in {"10-K", "10-K/A"}
                or fact.get("start") != f"{year}-01-01"
                or fact.get("end") != f"{year}-12-31"
            ):
                continue
            filed = date.fromisoformat(fact["filed"])
            if filed > as_of:
                continue
            accession = fact.get("accn")
            value = fact.get("val")
            if (
                filed <= date(year, 12, 31)
                or not isinstance(accession, str)
                or not re.fullmatch(r"\d{10}-\d{2}-\d{6}", accession)
                or type(value) is not int
            ):
                raise ValueError(f"Invalid SEC fact for {tag}, FY{year}: {fact!r}")
            candidates.append((filed, -priority, value, tag, accession))
    if not candidates:
        raise ValueError(f"No audited annual USD data for {tags}, FY{year} as of {as_of}")
    rank = max((filed, priority) for filed, priority, *_ in candidates)
    latest = [row for row in candidates if row[:2] == rank]
    if len({row[2] for row in latest}) != 1:
        raise ValueError(f"Conflicting annual USD values for {tags}, FY{year} in filings on {rank[0]}")
    return max(latest, key=lambda row: row[4])


def build_snapshot(companyfacts, through_year, as_of):
    if companyfacts.get("cik") != 1158114:
        raise ValueError("Expected AAOI Company Facts (CIK 1158114)")
    if through_year < FIRST_YEAR or through_year >= as_of.year:
        raise ValueError("Expected a completed fiscal year between 2013 and the as-of year")
    taxonomy = companyfacts["facts"]["us-gaap"]
    rows = []
    provenance = []
    for year in range(FIRST_YEAR, through_year + 1):
        annual = {}
        for metric, tags in METRICS.items():
            filed, _, value, tag, accession = select_annual_fact(taxonomy, tags, year, as_of)
            annual[metric] = value
            provenance.append((year, metric, tag, filed, accession))
        if annual["revenue"] <= 0 or annual["operating_expenses"] < 0:
            raise ValueError(f"Invalid revenue or operating expenses in FY{year}")
        row = {metric: f"{Decimal(value) / 1_000_000:.3f}" for metric, value in annual.items()}
        row.update(year=year, gross_margin=f"{Decimal(100 * annual['gross_profit']) / annual['revenue']:.6f}")
        rows.append(row)
    return rows, provenance


def refresh_snapshot(companyfacts, output, through_year, as_of):
    """Validate every requested year before atomically replacing the snapshot."""
    rows, provenance = build_snapshot(companyfacts, through_year, as_of)
    if output.exists():
        with output.open(encoding="utf-8", newline="") as existing:
            existing_years = {int(row["year"]) for row in csv.DictReader(existing)}
        if not existing_years.issubset({row["year"] for row in rows}):
            raise ValueError("Refusing to drop an existing fiscal year; use a separate output path")
    temp_path = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", newline="", dir=output.parent,
            prefix=f".{output.name}.", delete=False,
        ) as handle:
            temp_path = Path(handle.name)
            writer = csv.DictWriter(handle, COLUMNS, lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
        os.replace(temp_path, output)
    finally:
        if temp_path is not None:
            temp_path.unlink(missing_ok=True)
    return provenance


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--through-year", type=int, default=SNAPSHOT_YEAR)
    parser.add_argument("--as-of", type=date.fromisoformat, default=SNAPSHOT_AS_OF)
    parser.add_argument("--companyfacts-json", type=Path, help="Use a saved Company Facts response")
    parser.add_argument("--user-agent", default=os.getenv("SEC_USER_AGENT"), help="App and contact email for SEC API")
    args = parser.parse_args()
    if args.companyfacts_json is not None:
        with args.companyfacts_json.open(encoding="utf-8") as handle:
            companyfacts = json.load(handle)
    else:
        if not args.user_agent:
            parser.error("Specify --user-agent or set SEC_USER_AGENT for live SEC requests")
        companyfacts = get_companyfacts(args.user_agent)
    provenance = refresh_snapshot(companyfacts, args.output, args.through_year, args.as_of)
    for year, metric, tag, filed, accession in provenance:
        print(f"FY{year} {metric}: {tag}, filed {filed}, SEC accession {accession}")
    print(f"Saved {args.output}")


if __name__ == "__main__":
    main()
