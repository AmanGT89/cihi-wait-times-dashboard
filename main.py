# ============================================================
# main.py
# Canadian Hospital Wait Times Dashboard
# ------------------------------------------------------------
# This is the entry point. Run it with:
#     python main.py
#
# It shows an interactive text menu where the user can:
#   1. View a summary table (all 3 geographic levels)
#   2. Generate a grouped bar chart (latest year)
#   3. Generate a line chart (trend over years)
#   4. Generate a regional bar chart (WRHA vs. MB regions)
#   5. View a detailed procedure breakdown
#   Q. Quit
#
# Charts are saved as PNG files in the charts/ folder.
# ============================================================

# --- Standard library ---
from __future__ import annotations
from pathlib import Path    # for creating the charts/ folder

# --- Third-party ---
import pandas as pd

# --- Local modules ---
from load_data import (
    available_procedures,    # list of all procedures in the dataset
    filter_by_procedure,     # filter to one procedure
    filter_manitoba,         # filter to Manitoba rows
    filter_national,         # filter to Canada rows
    filter_wrha,             # filter to WRHA/Winnipeg rows
    latest_year,             # get the most recent fiscal year
    load_data,               # load and clean the Excel file
    sort_fiscal_years,       # sort fiscal year labels correctly
    summarize,               # aggregate mean values
    CIHI_DOWNLOAD_URL,       # real data download link
)
from visualize import (
    chart_procedure_comparison_latest,   # Chart 1
    chart_trend_for_procedure,           # Chart 2
    chart_wrha_vs_manitoba_regions,      # Chart 3
)


# ============================================================
# CONFIGURATION
# ============================================================

# Default path to look for the CIHI data file
DEFAULT_DATA_PATH = "data/cihi_wait_times.xlsx"

# Charts are saved here automatically
CHART_DIR = Path("charts")


# ============================================================
# ANSI COLOUR CODES
# These add colour to the terminal output on Mac, Linux,
# and Windows Terminal. Falls back to plain text if unsupported.
# ============================================================

RESET  = "\033[0m"
BOLD   = "\033[1m"
RED    = "\033[91m"    # Canadian Red — used for Canada data
BLUE   = "\033[94m"    # Manitoba Blue — used for Manitoba data
TEAL   = "\033[96m"    # WRHA Teal — used for Winnipeg/WRHA data
GREEN  = "\033[92m"    # Confirmation messages
GRAY   = "\033[90m"    # Subdued notes
YELLOW = "\033[93m"    # Warnings


# ============================================================
# UTILITY HELPERS
# ============================================================

def _chart_path(filename: str) -> str:
    """Create the charts/ folder if needed and return the full file path."""
    CHART_DIR.mkdir(exist_ok=True)
    return str(CHART_DIR / filename)


def _slugify(text: str) -> str:
    """Convert a procedure name to a safe filename (e.g. 'Hip Replacement' → 'hip_replacement')."""
    slug = "".join(c.lower() if c.isalnum() else "_" for c in text)
    return "_".join(p for p in slug.split("_") if p)


def _combined_levels(df: pd.DataFrame) -> pd.DataFrame:
    """Combine Canada, Manitoba, and WRHA rows into one DataFrame for summary display."""
    return pd.concat(
        [filter_national(df), filter_manitoba(df), filter_wrha(df)],
        ignore_index=True,
    )


# ============================================================
# PROCEDURE PICKER
# Shows a numbered list and asks the user to choose one.
# ============================================================

def _pick_procedure(df: pd.DataFrame) -> str | None:
    """Display all available procedures and return the user's selection."""
    procedures = available_procedures(df)
    if not procedures:
        print(f"\n{RED}[!] No procedures found in the dataset.{RESET}")
        return None

    print(f"\n{BOLD}  Available Procedures:{RESET}")
    for i, proc in enumerate(procedures, 1):
        print(f"    {BLUE}{i:>2}.{RESET}  {proc}")

    while True:
        raw = input(
            f"\n  Enter a number (1–{len(procedures)}), "
            f"or {BOLD}'c'{RESET} to cancel: "
        ).strip()

        if raw.lower() == "c":
            return None   # user cancelled — return to menu

        if raw.isdigit() and 1 <= int(raw) <= len(procedures):
            return procedures[int(raw) - 1]

        print(f"  {RED}[!] Please enter a number between 1 and {len(procedures)}.{RESET}")


# ============================================================
# MENU OPTION 1 — Summary table
# Displays a formatted Unicode table for the latest year,
# showing median wait time for each procedure across
# Canada, Manitoba, and WRHA/Winnipeg.
# ============================================================

def _print_summary_table(df: pd.DataFrame) -> None:
    """Print a colour-coded summary table to the terminal."""
    combined = _combined_levels(df)
    if combined.empty:
        print(f"\n  {RED}[!] No data found for the three geographic levels.{RESET}")
        return

    year  = latest_year(combined)
    yr_df = combined[combined["fiscal_year"] == year]

    # Pivot: rows = procedures, columns = geographic levels
    pivot = (
        yr_df.groupby(["procedure", "level"])["value"]
        .mean()
        .round(0)
        .astype("Int64")   # Int64 supports NaN in integer columns
        .unstack("level")
    )

    # Keep columns in a logical order
    for col in ["Canada", "Manitoba", "WRHA / Winnipeg"]:
        if col not in pivot.columns:
            pivot[col] = pd.NA   # fill missing columns with N/A

    pivot = pivot[["Canada", "Manitoba", "WRHA / Winnipeg"]]

    # ── Print the header ──
    title = f"CIHI CANADIAN HOSPITAL WAIT TIMES  |  {year}"
    sub   = "Metric: Median Wait Time in Days  ·  Source: CIHI"
    sep   = "─" * 88
    print(f"\n{BOLD}{BLUE}  {sep}{RESET}")
    print(f"{BOLD}{BLUE}  {title}{RESET}")
    print(f"{BOLD}{BLUE}  {sub}{RESET}")
    print(f"{BOLD}{BLUE}  {sep}{RESET}")

    # ── Print column headers ──
    print(
        f"  {BOLD}{'Procedure':<34}{RESET}  "
        f"{BOLD}{RED}{'Canada':>14}{RESET}  "
        f"{BOLD}{BLUE}{'Manitoba':>14}{RESET}  "
        f"{BOLD}{TEAL}{'WRHA/Winnipeg':>14}{RESET}"
    )
    print(f"  {'─'*34}  {'─'*14}  {'─'*14}  {'─'*14}")

    # ── Print one row per procedure ──
    for proc, row in pivot.iterrows():
        def fmt(col: str) -> str:
            """Format a value as '135 days' or 'N/A'."""
            v = row.get(col, pd.NA)
            return "N/A" if pd.isna(v) else f"{v} days"

        print(
            f"  {BOLD}{proc:<34}{RESET}  "
            f"{RED}{fmt('Canada'):>14}{RESET}  "
            f"{BLUE}{fmt('Manitoba'):>14}{RESET}  "
            f"{TEAL}{fmt('WRHA / Winnipeg'):>14}{RESET}"
        )

    print(f"  {'─'*34}  {'─'*14}  {'─'*14}  {'─'*14}\n")


# ============================================================
# MENU OPTION 5 — Procedure detail view
# Shows the latest wait time, historical average, maximum,
# and percentage change over the full date range for one
# procedure across all three geographic levels.
# ============================================================

def _print_procedure_detail(df: pd.DataFrame, procedure: str) -> None:
    """Print a detailed breakdown for one user-selected procedure."""
    proc_df = filter_by_procedure(_combined_levels(df), procedure)
    if proc_df.empty:
        print(f"\n  {RED}[!] No data found for {procedure!r}.{RESET}")
        return

    years     = sort_fiscal_years(proc_df["fiscal_year"])
    base_year = years[0]    # earliest year — used for change calculation
    last_year = years[-1]   # most recent year

    # ── Header ──
    title = f"DETAILED ANALYSIS: {procedure.upper()}"
    print(f"\n{BOLD}{BLUE}  {'─'*92}{RESET}")
    print(f"{BOLD}{BLUE}  {title}{RESET}")
    print(f"{BOLD}{BLUE}  {'─'*92}{RESET}")
    print(
        f"  {BOLD}{'Geographic Level':<28}{RESET}  "
        f"{'Latest':>12}  {'Avg (all years)':>16}  "
        f"{'Max':>10}  {'Change':>18}"
    )
    print(f"  {'─'*28}  {'─'*12}  {'─'*16}  {'─'*10}  {'─'*18}")

    # ── One row per geographic level ──
    for label, color, filter_fn in [
        ("Canada (National)",     RED,  filter_national),
        ("Manitoba (Provincial)", BLUE, filter_manitoba),
        ("WRHA / Winnipeg",       TEAL, filter_wrha),
    ]:
        sub = filter_fn(proc_df)
        if sub.empty:
            print(
                f"  {color}{label:<28}{RESET}  "
                f"{'N/A':>12}  {'N/A':>16}  {'N/A':>10}  {'N/A':>18}"
            )
            continue

        latest_val = sub[sub["fiscal_year"] == last_year]["value"].mean()
        base_val   = sub[sub["fiscal_year"] == base_year]["value"].mean()
        avg_val    = sub["value"].mean()
        max_val    = sub["value"].max()

        # Format each value safely, handling NaN
        latest_s = f"{latest_val:.0f} days" if not pd.isna(latest_val) else "N/A"
        avg_s    = f"{avg_val:.1f} days"    if not pd.isna(avg_val)    else "N/A"
        max_s    = f"{max_val:.0f} days"    if not pd.isna(max_val)    else "N/A"

        # Calculate percentage change from earliest to latest year
        if not pd.isna(latest_val) and not pd.isna(base_val) and base_val != 0:
            pct  = ((latest_val - base_val) / base_val) * 100
            sign = "+" if pct > 0 else ""
            # Green = improved (shorter waits), Red = worsened (longer waits)
            if pct < 0:
                trend_s = f"{GREEN}{sign}{pct:.1f}%{RESET}"
            elif pct > 0:
                trend_s = f"{RED}{sign}{pct:.1f}%{RESET}"
            else:
                trend_s = "  0.0%"
        else:
            trend_s = "N/A"

        print(
            f"  {color}{label:<28}{RESET}  "
            f"{latest_s:>12}  {avg_s:>16}  {max_s:>10}  {trend_s:>18}"
        )

    print(f"  {'─'*28}  {'─'*12}  {'─'*16}  {'─'*10}  {'─'*18}")
    print(f"  {GRAY}Change = {base_year} → {last_year}{RESET}\n")


# ============================================================
# BANNER AND MENU DISPLAY
# ============================================================

def _print_banner() -> None:
    """Print the dashboard title banner on startup."""
    print(f"\n{BOLD}{RED}{'═'*68}{RESET}")
    print(f"{BOLD}{RED}{'  🏥  CANADIAN HOSPITAL WAIT TIMES DASHBOARD':^68}{RESET}")
    print(f"{BOLD}{RED}{'  CIHI Public Data  |  Canada · Manitoba · WRHA/Winnipeg':^68}{RESET}")
    print(f"{BOLD}{RED}{'═'*68}{RESET}")


def _print_menu() -> None:
    """Print the numbered main menu."""
    print(f"""
{BOLD}{BLUE}  MAIN MENU{RESET}
  {'─'*50}
  {BOLD}1{RESET}  Summary table      (all 3 geographic levels)
  {BOLD}2{RESET}  Chart: Comparison  (all procedures, latest year)
  {BOLD}3{RESET}  Chart: Trend       (one procedure, all years)
  {BOLD}4{RESET}  Chart: MB Regions  (WRHA vs. other RHAs)
  {BOLD}5{RESET}  Procedure detail   (stats + trend for one procedure)
  {BOLD}Q{RESET}  Quit
  {'─'*50}""")


# ============================================================
# MAIN FUNCTION — entry point
# ============================================================

def main() -> None:
    """Run the interactive terminal dashboard."""
    _print_banner()

    # Ask where the data file is; press Enter to use the default path
    path = input(
        f"\n  CIHI XLSX path [press Enter for default: {DEFAULT_DATA_PATH}]: "
    ).strip() or DEFAULT_DATA_PATH

    print(f"\n  {GRAY}To use real CIHI data, download from:{RESET}")
    print(f"  {GRAY}{CIHI_DOWNLOAD_URL}{RESET}")
    print(f"  {GRAY}Save as: data/cihi_wait_times.xlsx{RESET}\n")

    # Load the data (auto-generates mock data if file is not found)
    try:
        df = load_data(path)
    except Exception as exc:
        print(f"\n  {RED}[!] Could not load data: {exc}{RESET}")
        return

    print(f"  {GREEN}✔  {len(df):,} records loaded successfully.{RESET}")

    # ── Main menu loop ──
    while True:
        _print_menu()
        choice = input("  Your choice: ").strip().lower()

        # ── Quit ──
        if choice in {"q", "quit", "exit"}:
            print(f"\n  {GREEN}Goodbye! 👋{RESET}\n")
            break

        # ── Option 1: Summary table ──
        elif choice == "1":
            _print_summary_table(df)

        # ── Option 2: Grouped bar chart (latest year, all procedures) ──
        elif choice == "2":
            out = _chart_path("procedure_comparison_latest.png")
            print(f"\n  {GREEN}Generating chart — close the chart window to return…{RESET}")
            chart_procedure_comparison_latest(df, output_path=out)

        # ── Option 3: Line chart trend (user picks procedure) ──
        elif choice == "3":
            proc = _pick_procedure(df)
            if proc:
                out = _chart_path(f"trend_{_slugify(proc)}.png")
                print(f"\n  {GREEN}Generating trend chart for: {proc}{RESET}")
                chart_trend_for_procedure(df, proc, output_path=out)

        # ── Option 4: Horizontal bar chart (WRHA vs. MB regions) ──
        elif choice == "4":
            proc = _pick_procedure(df)
            if proc:
                out = _chart_path(f"wrha_regions_{_slugify(proc)}.png")
                print(f"\n  {GREEN}Generating regional chart for: {proc}{RESET}")
                chart_wrha_vs_manitoba_regions(df, proc, output_path=out)

        # ── Option 5: Detailed procedure breakdown ──
        elif choice == "5":
            proc = _pick_procedure(df)
            if proc:
                _print_procedure_detail(df, proc)

        # ── Invalid input ──
        else:
            print(f"\n  {RED}[!] Please choose 1, 2, 3, 4, 5, or Q.{RESET}")


# Run main() only when this file is executed directly (not when imported)
if __name__ == "__main__":
    main()
