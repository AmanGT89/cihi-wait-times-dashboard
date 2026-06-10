# ============================================================
# load_data.py
# Canadian Hospital Wait Times Dashboard
# ------------------------------------------------------------
# This file handles everything related to data:
#   - Downloading instructions for real CIHI data
#   - Auto-generating mock data if no file is found
#   - Loading and cleaning the Excel workbook
#   - Filtering data by geography and procedure
#   - Summarizing results for display
# ============================================================

# --- Standard library imports ---
from __future__ import annotations   # allows newer type hints on older Python
from pathlib import Path             # cross-platform file path handling
from typing import Iterable          # for type hints on lists/iterables

# --- Third-party imports ---
import numpy as np    # numerical operations and reproducible random numbers
import pandas as pd   # data loading, cleaning, and filtering


# ============================================================
# CONFIGURATION — edit these if your CIHI file looks different
# ============================================================

# Default path where the dashboard looks for the data file
DATA_PATH = Path("data/cihi_wait_times.xlsx")

# Direct download link for the real CIHI data file (free, public)
CIHI_DOWNLOAD_URL = (
    "https://www.cihi.ca/sites/default/files/document/"
    "wait-times-priority-procedures-in-canada-data-tables-en.xlsx"
)

# Column name aliases: the loader tries each name in order until it finds a match.
# This handles CIHI changing column labels between annual releases.
COLUMN_ALIASES = {
    "procedure": ["procedure", "indicator", "surgery", "treatment"],
    "year":      ["fiscal year", "year", "reporting year", "data year"],
    "geography": ["geography", "region", "province/territory",
                  "province", "health region"],
    "value":     ["value", "percent", "percentage", "wait time",
                  "result", "median", "indicator result",
                  "median wait time (days)"],
}

# Geographic filter keywords for each region.
# Add synonyms here if your CIHI file uses different wording.
REGION_LABELS: dict[str, list[str]] = {
    "canada":           ["canada"],
    "manitoba":         ["manitoba", "mb"],
    "wrha":             ["winnipeg", "wrha",
                         "winnipeg regional health authority"],
    "prairie_mountain": ["prairie mountain"],
    "interlake":        ["interlake", "interlake-eastern",
                         "interlake eastern"],
    "northern":         ["northern"],
    "brandon":          ["brandon"],
}

# Human-readable display names shown in charts and tables
REGION_DISPLAY_NAMES: dict[str, str] = {
    "canada":           "Canada",
    "manitoba":         "Manitoba",
    "wrha":             "WRHA / Winnipeg",
    "prairie_mountain": "Prairie Mountain",
    "interlake":        "Interlake",
    "northern":         "Northern",
    "brandon":          "Brandon",
}


# ============================================================
# MOCK DATA GENERATOR
# Runs automatically if the real CIHI file is not present.
# Produces realistic wait time numbers based on known trends
# including the COVID-19 pandemic spike (2020-2022).
# ============================================================

def _generate_mock_excel(file_path: Path) -> None:
    """Create a realistic CIHI-style XLSX so the dashboard works immediately."""

    # Procedures included in the CIHI priority procedures report
    procedures = [
        "Hip Replacement",
        "Knee Replacement",
        "Cataract Surgery",
        "MRI Scan",
        "CT Scan",
        "Coronary Artery Bypass Graft (CABG)",
    ]

    # Fiscal years covered (CIHI reports April–September each year)
    years = [
        "2018-2019", "2019-2020", "2020-2021",
        "2021-2022", "2022-2023", "2023-2024", "2024-2025",
    ]

    # All regions included in the dataset
    regions_info = [
        {"Region": "Canada",                                    "Level": "National"},
        {"Region": "Manitoba",                                  "Level": "Provincial"},
        {"Region": "Winnipeg Regional Health Authority (WRHA)", "Level": "Regional"},
        {"Region": "Prairie Mountain",                          "Level": "Regional"},
        {"Region": "Interlake",                                 "Level": "Regional"},
        {"Region": "Northern",                                  "Level": "Regional"},
        {"Region": "Brandon",                                   "Level": "Regional"},
    ]

    # Approximate 2018-2019 baseline median wait times in days (based on real CIHI data)
    base_wait = {
        "Hip Replacement":                      110,
        "Knee Replacement":                     125,
        "Cataract Surgery":                      55,
        "MRI Scan":                              45,
        "CT Scan":                               18,
        "Coronary Artery Bypass Graft (CABG)":  15,
    }

    # Manitoba and regional waits are proportionally longer than the national average
    region_multiplier = {
        "Canada":                                    1.00,
        "Manitoba":                                  1.25,
        "Winnipeg Regional Health Authority (WRHA)": 1.30,
        "Prairie Mountain":                          1.15,
        "Interlake":                                 1.20,
        "Northern":                                  1.10,
        "Brandon":                                   1.12,
    }

    # COVID-19 caused wait times to spike in 2020-2022 then gradually recover
    year_multiplier = {
        "2018-2019": 1.00,
        "2019-2020": 1.05,
        "2020-2021": 1.25,   # pandemic backlog peak
        "2021-2022": 1.35,   # continued backlog
        "2022-2023": 1.20,   # beginning of recovery
        "2023-2024": 1.12,
        "2024-2025": 1.08,
    }

    rows = []
    for proc in procedures:
        for region_info in regions_info:
            region = region_info["Region"]
            is_cabg       = (proc == "Coronary Artery Bypass Graft (CABG)")
            is_rural_rha  = (region_info["Level"] == "Regional"
                             and "Winnipeg" not in region)

            for yr in years:
                # CABG is centralized at WRHA — rural RHAs have no data for it
                if is_cabg and is_rural_rha:
                    median_val = np.nan
                else:
                    # Use a fixed seed so numbers don't change between runs
                    seed = (len(proc) + len(region) + len(yr)) % 100
                    rng  = np.random.default_rng(seed)
                    noise = rng.uniform(-0.04, 0.04)   # ±4% variation
                    median_val = round(
                        base_wait[proc]
                        * region_multiplier[region]
                        * year_multiplier[yr]
                        * (1 + noise)
                    )

                rows.append({
                    "Fiscal Year":              yr,
                    "Region":                   region,
                    "Procedure":                proc,
                    "Median Wait Time (Days)":  median_val,
                })

    # Save to Excel in the data/ subfolder
    file_path.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(rows).to_excel(
        file_path, index=False, sheet_name="Wait Times Data"
    )
    print(f"[INFO] Mock data created at: {file_path}")
    print("[INFO] To use real CIHI data, download the XLSX from:")
    print(f"       {CIHI_DOWNLOAD_URL}")
    print("[INFO] Save it as: data/cihi_wait_times.xlsx\n")


# ============================================================
# COLUMN DETECTION
# Finds the right column even if the name differs slightly.
# ============================================================

def _normalize(text: object) -> str:
    """Lowercase and strip whitespace for consistent comparison."""
    return str(text).strip().lower()


def _find_column(columns: Iterable[str], aliases: Iterable[str]) -> str:
    """
    Search the DataFrame columns for any name that matches one of the aliases.
    Tries exact match first, then partial match (e.g. 'median' inside a longer name).
    Raises KeyError with a clear message if nothing is found.
    """
    normalized = {_normalize(c): c for c in columns}

    # Exact match
    for alias in aliases:
        if _normalize(alias) in normalized:
            return normalized[_normalize(alias)]

    # Partial match — e.g. alias "median" matches column "Median Wait Time (Days)"
    for col in columns:
        if any(_normalize(a) in _normalize(col) for a in aliases):
            return col

    raise KeyError(
        "Could not find a column matching any of: "
        + ", ".join(str(a) for a in aliases)
        + "\nCheck COLUMN_ALIASES in load_data.py and update if needed."
    )


def _find_optional_column(columns: Iterable[str],
                            aliases: Iterable[str]) -> str | None:
    """Like _find_column but returns None instead of raising an error."""
    try:
        return _find_column(columns, aliases)
    except KeyError:
        return None


# ============================================================
# COLUMN STANDARDIZATION
# Renames whatever columns the CIHI file uses to consistent
# internal names: procedure, fiscal_year, geography, value.
# ============================================================

def _standardize_columns(df: pd.DataFrame) -> pd.DataFrame:
    """Rename, filter, and clean columns into a standard layout."""

    # Try to find separate province and region columns (some CIHI editions have both)
    province_col = _find_optional_column(df.columns,
                                          ["province", "province/territory"])
    region_col   = _find_optional_column(df.columns,
                                          ["region", "health region"])

    # Build rename map for the required columns
    rename_map = {
        _find_column(df.columns, COLUMN_ALIASES["procedure"]): "procedure",
        _find_column(df.columns, COLUMN_ALIASES["year"]):      "fiscal_year",
        _find_column(df.columns, COLUMN_ALIASES["value"]):     "value",
    }
    cleaned = df.rename(columns=rename_map)

    # Build the geography column — prefer region; fall back to province
    if province_col and region_col and province_col != region_col:
        cleaned["geography"] = df[region_col].fillna(df[province_col])
    else:
        geo_col = _find_column(df.columns, COLUMN_ALIASES["geography"])
        cleaned = cleaned.rename(columns={geo_col: "geography"})

    # Keep only the four standard columns
    cleaned = cleaned[["procedure", "fiscal_year", "geography", "value"]].copy()

    # Remove rows where key fields are missing
    cleaned = cleaned.dropna(subset=["procedure", "fiscal_year", "geography"])

    # Strip whitespace from text columns
    cleaned["procedure"]   = cleaned["procedure"].astype(str).str.strip()
    cleaned["fiscal_year"] = cleaned["fiscal_year"].astype(str).str.strip()
    cleaned["geography"]   = cleaned["geography"].astype(str).str.strip()

    # Convert value to a number; replace anything non-numeric (e.g. "n/a") with NaN
    cleaned["value"] = pd.to_numeric(cleaned["value"], errors="coerce")
    cleaned = cleaned.dropna(subset=["value"])

    # Remove any blank-string rows that slipped through
    cleaned = cleaned[cleaned["procedure"].str.len() > 0]
    cleaned = cleaned[cleaned["geography"].str.len() > 0]

    return cleaned.reset_index(drop=True)


# ============================================================
# LOAD FUNCTION — main entry point
# ============================================================

def load_data(path: str | Path = DATA_PATH) -> pd.DataFrame:
    """
    Load the CIHI XLSX workbook and return a clean DataFrame.

    If the file does not exist, the mock data generator runs first
    so the dashboard always starts without errors.

    Returns a DataFrame with columns:
        procedure   — name of the medical procedure
        fiscal_year — e.g. "2023-2024"
        geography   — region or province name
        value       — median wait time in days
    """
    workbook_path = Path(path)

    # Auto-generate mock data if real file is missing
    if not workbook_path.exists():
        print(f"[INFO] '{workbook_path}' not found.")
        _generate_mock_excel(workbook_path)

    # Read the first sheet; skip entirely blank leading rows if present
    df = pd.read_excel(workbook_path, sheet_name=0, header=0)

    # Some CIHI editions return a dict of sheets — take the first one
    if isinstance(df, dict):
        df = next(iter(df.values()))

    return _standardize_columns(df)


# ============================================================
# GEOGRAPHIC FILTER FUNCTIONS
# Each function returns a subset of the DataFrame tagged with
# a human-readable "level" column for chart legends.
# ============================================================

def _filter_region(df: pd.DataFrame, region_key: str) -> pd.DataFrame:
    """
    Internal helper: filter rows whose geography matches any label
    for the given region key, then tag them with the display name.
    """
    labels = REGION_LABELS[region_key]
    geo    = df["geography"].astype(str).str.lower()

    # Keep rows where any keyword appears in the geography string
    mask   = geo.apply(lambda v: any(label in v for label in labels))
    result = df[mask].copy()
    result["level"] = REGION_DISPLAY_NAMES[region_key]
    return result


def filter_national(df: pd.DataFrame) -> pd.DataFrame:
    """Return only Canada-level (national) rows."""
    return _filter_region(df, "canada")


def filter_manitoba(df: pd.DataFrame) -> pd.DataFrame:
    """Return only Manitoba provincial rows."""
    return _filter_region(df, "manitoba")


def filter_wrha(df: pd.DataFrame) -> pd.DataFrame:
    """Return only Winnipeg / WRHA regional rows."""
    return _filter_region(df, "wrha")


def filter_by_procedure(df: pd.DataFrame, procedure: str) -> pd.DataFrame:
    """Return rows for an exact procedure name (case-insensitive)."""
    return df[
        df["procedure"].str.lower() == procedure.strip().lower()
    ].copy()


def filter_manitoba_region(df: pd.DataFrame, region_key: str) -> pd.DataFrame:
    """Return rows for one specific Manitoba regional health authority."""
    if region_key not in REGION_LABELS:
        raise KeyError(
            f"Unknown region key: {region_key!r}. "
            f"Valid keys: {list(REGION_LABELS.keys())}"
        )
    return _filter_region(df, region_key)


# ============================================================
# FISCAL YEAR HELPERS
# CIHI uses labels like "2023-2024" — these helpers sort them
# correctly by extracting the ending year number.
# ============================================================

def _fiscal_year_sort_key(year: str) -> tuple[int, str]:
    """Sort key: extract the last 4 digits as an integer for numeric ordering."""
    digits = "".join(c for c in year if c.isdigit())
    return (int(digits[-4:]) if len(digits) >= 4 else -1, year)


def sort_fiscal_years(years: pd.Series | Iterable[str]) -> list[str]:
    """Return a sorted list of fiscal year labels (oldest to newest)."""
    unique = pd.Series(years).dropna().astype(str).unique()
    if len(unique) == 0:
        raise ValueError("No fiscal years found in the data.")
    return sorted(unique, key=_fiscal_year_sort_key)


def latest_year(df: pd.DataFrame) -> str:
    """Return the most recent fiscal year present in the DataFrame."""
    return sort_fiscal_years(df["fiscal_year"])[-1]


# ============================================================
# SUMMARY FUNCTION
# Aggregates data by level, procedure, and year for display.
# ============================================================

def summarize(df: pd.DataFrame) -> pd.DataFrame:
    """
    Return a summary DataFrame with mean wait time per
    level, procedure, and fiscal year.

    The 'level' column comes from the filter functions above
    (e.g. 'Canada', 'Manitoba', 'WRHA / Winnipeg').
    If 'level' is absent, falls back to the raw 'geography' column.
    """
    if df.empty:
        return pd.DataFrame(
            columns=["level", "procedure", "fiscal_year",
                     "mean_value", "records"]
        )

    level_source = "level" if "level" in df.columns else "geography"

    result = (
        df.groupby([level_source, "procedure", "fiscal_year"], dropna=False)
        .agg(mean_value=("value", "mean"), records=("value", "size"))
        .reset_index()
        .rename(columns={level_source: "level"})
        .sort_values(["procedure", "fiscal_year", "level"])
    )
    result["mean_value"] = result["mean_value"].round(1)
    return result.reset_index(drop=True)


def available_procedures(df: pd.DataFrame) -> list[str]:
    """Return an alphabetically sorted list of all procedure names in the data."""
    return sorted(df["procedure"].dropna().astype(str).unique())
# Internal column name for % meeting benchmark (used by Chart 4)
COL_BENCHMARK_OPTIONAL = "benchmark_pct"