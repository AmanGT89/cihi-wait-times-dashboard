# ============================================================
# main.py
# Canadian Hospital Wait Times Dashboard
# ------------------------------------------------------------
# Entry point. Run with:
#     python main.py                        ← interactive menu
#     python main.py --procedure "Hip Replacement"  ← skip menu
#
# Menu options:
#   1. Summary table        (all 3 geographic levels)
#   2. Chart: Comparison    (all procedures, latest year)
#   3. Chart: Trend         (one procedure, all years)
#   4. Chart: MB Regions    (WRHA vs. other RHAs)
#   5. Chart: Benchmark %   (% meeting 182-day standard over time)
#   6. Procedure detail     (stats + trend for one procedure)
#   7. Export to CSV        (save summary table as a CSV file)
#   Q. Quit
#
# Phase 1 features added:
#   - --procedure command-line argument (skip the picker)
#   - Menu option 5: Chart 4 — % meeting benchmark over time
#   - Menu option 7: Export summary to CSV
# ============================================================

# --- Standard library ---
from __future__ import annotations
import argparse          # parses --procedure command-line argument
import csv               # writes the CSV export file
from pathlib import Path

# --- Third-party ---
import pandas as pd

# --- Local modules ---
from load_data import (
    available_procedures,
    filter_by_procedure,
    filter_manitoba,
    filter_national,
    filter_wrha,
    latest_year,
    load_data,
    sort_fiscal_years,
    summarize,
    CIHI_DOWNLOAD_URL,
)
from visualize import (
    chart_procedure_comparison_latest,   # Chart 1
    chart_trend_for_procedure,           # Chart 2
    chart_wrha_vs_manitoba_regions,      # Chart 3
    chart_benchmark_trend,               # Chart 4 (new)
)


# ============================================================
# CONFIGURATION
# ============================================================

DEFAULT_DATA_PATH = "data/cihi_wait_times.xlsx"
CHART_DIR  = Path("charts")    # PNG chart outputs saved here
EXPORT_DIR = Path("exports")   # CSV exports saved here


# ============================================================
# ANSI COLOUR CODES
# Add colour to the terminal. Falls back gracefully if the
# terminal doesn't support ANSI (e.g. Windows CMD).
# ============================================================

RESET  = "\033[0m"
BOLD   = "\033[1m"
RED    = "\033[91m"    # Canadian Red
BLUE   = "\033[94m"    # Manitoba Blue
TEAL   = "\033[96m"    # WRHA Teal
GREEN  = "\033[92m"    # Success messages
GRAY   = "\033[90m"    # Subdued notes
YELLOW = "\033[93m"    # Warnings


# ============================================================
# COMMAND-LINE ARGUMENT PARSER
# Allows power users to run:
#   python main.py --procedure "Hip Replacement"
# This pre-selects the procedure and skips the picker menu
# for options 3, 4, 5, and 6.
# ============================================================

def _parse_args() -> argparse.Namespace:
    """Parse optional command-line arguments."""
    parser = argparse.ArgumentParser(
        description="Canadian Hospital Wait Times Dashboard"
    )
    parser.add_argument(
        "--procedure",
        type=str,
        default=None,
        help=(
            'Pre-select a procedure to skip the picker menu. '
            'Example: --procedure "Hip Replacement"'
        ),
    )
    parser.add_argument(
        "--data",
        type=str,
        default=DEFAULT_DATA_PATH,
        help=f"Path to the CIHI XLSX file (default: {DEFAULT_DATA_PATH})",
    )
    return parser.parse_args()


# ============================================================
# UTILITY HELPERS
# ============================================================

def _chart_path(filename: str) -> str:
    """Create the charts/ folder and return the full file path."""
    CHART_DIR.mkdir(exist_ok=True)
    return str(CHART_DIR / filename)


def _export_path(filename: str) -> str:
    """Create the exports/ folder and return the full file path."""
    EXPORT_DIR.mkdir(exist_ok=True)
    return str(EXPORT_DIR / filename)


def _slugify(text: str) -> str:
    """Convert procedure name to a safe filename segment."""
    slug = "".join(c.lower() if c.isalnum() else "_" for c in text)
    return "_".join(p for p in slug.split("_") if p)


def _combined_levels(df: pd.DataFrame) -> pd.DataFrame:
    """Merge Canada, Manitoba, and WRHA rows into one DataFrame."""
    return pd.concat(
        [filter_national(df), filter_manitoba(df), filter_wrha(df)],
        ignore_index=True,
    )


# ============================================================
# PROCEDURE PICKER
# Shows a numbered list and returns the user's choice.
# If --procedure was passed on the command line, skips this.
# ============================================================

def _pick_procedure(df: pd.DataFrame,
                    preselected: str | None = None) -> str | None:
    """
    Return a procedure name either from the command-line argument
    or by showing the user a numbered list to choose from.
    """
    # If --procedure was passed and it matches something in the data, use it
    if preselected:
        procedures = available_procedures(df)
        # Case-insensitive match
        for p in procedures:
            if p.lower() == preselected.strip().lower():
                print(f"\n  {GREEN}Using pre-selected procedure: {p}{RESET}")
                return p
        print(
            f"\n  {YELLOW}[!] '--procedure {preselected}' not found in data. "
            f"Showing picker instead.{RESET}"
        )

    # Interactive picker
    procedures = available_procedures(df)
    if not procedures:
        print(f"\n  {RED}[!] No procedures found in the dataset.{RESET}")
        return None

    print(f"\n{BOLD}  Available procedures:{RESET}")
    for i, proc in enumerate(procedures, 1):
        print(f"    {BLUE}{i:>2}.{RESET}  {proc}")

    while True:
        raw = input(
            f"\n  Enter a number (1–{len(procedures)}), "
            f"or {BOLD}'c'{RESET} to cancel: "
        ).strip()
        if raw.lower() == "c":
            return None
        if raw.isdigit() and 1 <= int(raw) <= len(procedures):
            return procedures[int(raw) - 1]
        print(f"  {RED}[!] Please enter a number between 1 and {len(procedures)}.{RESET}")


# ============================================================
# MENU OPTION 1 — Summary table
# Prints a colour-coded Unicode table to the terminal.
# ============================================================

def _print_summary_table(df: pd.DataFrame) -> None:
    """Display a formatted summary table for the latest fiscal year."""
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
        .astype("Int64")
        .unstack("level")
    )

    # Ensure all three columns exist even if data is missing for one
    for col in ["Canada", "Manitoba", "WRHA / Winnipeg"]:
        if col not in pivot.columns:
            pivot[col] = pd.NA
    pivot = pivot[["Canada", "Manitoba", "WRHA / Winnipeg"]]

    # ── Header ──
    title = f"CIHI CANADIAN HOSPITAL WAIT TIMES  |  {year}"
    sub   = "Metric: Median Wait Time in Days  ·  Source: CIHI"
    sep   = "─" * 88
    print(f"\n{BOLD}{BLUE}  {sep}{RESET}")
    print(f"{BOLD}{BLUE}  {title}{RESET}")
    print(f"{BOLD}{BLUE}  {sub}{RESET}")
    print(f"{BOLD}{BLUE}  {sep}{RESET}")

    # ── Column headers ──
    print(
        f"  {BOLD}{'Procedure':<34}{RESET}  "
        f"{BOLD}{RED}{'Canada':>14}{RESET}  "
        f"{BOLD}{BLUE}{'Manitoba':>14}{RESET}  "
        f"{BOLD}{TEAL}{'WRHA/Winnipeg':>14}{RESET}"
    )
    print(f"  {'─'*34}  {'─'*14}  {'─'*14}  {'─'*14}")

    # ── One row per procedure ──
    for proc, row in pivot.iterrows():
        def fmt(col: str) -> str:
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
# MENU OPTION 6 — Procedure detail view
# Historical stats for one procedure across all 3 levels.
# ============================================================

def _print_procedure_detail(df: pd.DataFrame, procedure: str) -> None:
    """Detailed breakdown: latest, average, max, and % change."""
    proc_df = filter_by_procedure(_combined_levels(df), procedure)
    if proc_df.empty:
        print(f"\n  {RED}[!] No data for {procedure!r}.{RESET}")
        return

    years     = sort_fiscal_years(proc_df["fiscal_year"])
    base_year = years[0]
    last_year = years[-1]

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

        latest_s = f"{latest_val:.0f} days" if not pd.isna(latest_val) else "N/A"
        avg_s    = f"{avg_val:.1f} days"    if not pd.isna(avg_val)    else "N/A"
        max_s    = f"{max_val:.0f} days"    if not pd.isna(max_val)    else "N/A"

        if not pd.isna(latest_val) and not pd.isna(base_val) and base_val != 0:
            pct  = ((latest_val - base_val) / base_val) * 100
            sign = "+" if pct > 0 else ""
            # Green = shorter waits (improvement), Red = longer waits (decline)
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
# MENU OPTION 7 — Export summary to CSV
# Saves the summary table as a CSV file in exports/ folder.
# Users can open this in Excel, Google Sheets, or Power BI.
# ============================================================

def _export_csv(df: pd.DataFrame) -> None:
    """
    Export the full summary table (all procedures, all years,
    all three geographic levels) to a CSV file.

    The CSV can be opened directly in Excel or used as a
    data source for Power BI or Google Sheets.
    """
    combined = _combined_levels(df)
    if combined.empty:
        print(f"\n  {RED}[!] No data to export.{RESET}")
        return

    # Build summary: mean wait per level, procedure, and year
    summary = summarize(combined)

    if summary.empty:
        print(f"\n  {RED}[!] Summary is empty — nothing to export.{RESET}")
        return

    # Name the file with the latest year so exports don't overwrite each other
    year     = latest_year(combined)
    filename = f"cihi_wait_times_summary_{year.replace('/', '-')}.csv"
    out_path = _export_path(filename)

    # Write CSV — standard column order for readability
    summary.to_csv(out_path, index=False)

    print(f"\n  {GREEN}✔  Exported {len(summary)} rows to:{RESET}")
    print(f"     {out_path}")
    print(f"  {GRAY}Open in Excel, Google Sheets, or Power BI.{RESET}\n")


# ============================================================
# BANNER AND MENU
# ============================================================

def _print_banner() -> None:
    """Print the dashboard title on startup."""
    print(f"\n{BOLD}{RED}{'═'*68}{RESET}")
    print(f"{BOLD}{RED}{'  🏥  CANADIAN HOSPITAL WAIT TIMES DASHBOARD':^68}{RESET}")
    print(f"{BOLD}{RED}{'  CIHI Public Data  |  Canada · Manitoba · WRHA/Winnipeg':^68}{RESET}")
    print(f"{BOLD}{RED}{'═'*68}{RESET}")


def _print_menu() -> None:
    """Print the numbered main menu."""
    print(f"""
{BOLD}{BLUE}  MAIN MENU{RESET}
  {'─'*54}
  {BOLD}1{RESET}  Summary table       (all 3 geographic levels)
  {BOLD}2{RESET}  Chart: Comparison   (all procedures, latest year)
  {BOLD}3{RESET}  Chart: Trend        (one procedure, all years)
  {BOLD}4{RESET}  Chart: MB Regions   (WRHA vs. other RHAs)
  {BOLD}5{RESET}  Chart: Benchmark %  (% meeting 182-day standard)
  {BOLD}6{RESET}  Procedure detail    (stats + trend summary)
  {BOLD}7{RESET}  Export to CSV       (save summary to exports/)
  {BOLD}Q{RESET}  Quit
  {'─'*54}""")


# ============================================================
# MAIN — entry point
# ============================================================

def main() -> None:
    """Run the interactive terminal dashboard."""
    # ── Parse command-line arguments ──
    args = _parse_args()

    _print_banner()

    # Use --data path if provided, otherwise prompt
    if args.data != DEFAULT_DATA_PATH:
        path = args.data
    else:
        path = input(
            f"\n  CIHI XLSX path [press Enter for default: {DEFAULT_DATA_PATH}]: "
        ).strip() or DEFAULT_DATA_PATH

    print(f"\n  {GRAY}Real CIHI data: {CIHI_DOWNLOAD_URL}{RESET}")
    print(f"  {GRAY}Save as: data/cihi_wait_times.xlsx{RESET}\n")

    try:
        df = load_data(path)
    except Exception as exc:
        print(f"\n  {RED}[!] Could not load data: {exc}{RESET}")
        return

    print(f"  {GREEN}✔  {len(df):,} records loaded successfully.{RESET}")

    # ── If --procedure was given, show it ──
    if args.procedure:
        print(
            f"  {GREEN}✔  Pre-selected procedure: {args.procedure}{RESET}\n"
            f"  {GRAY}Options 3, 4, 5, 6 will use this procedure automatically.{RESET}"
        )

    # ── Main menu loop ──
    while True:
        _print_menu()
        choice = input("  Your choice: ").strip().lower()

        # ── Quit ──
        if choice in {"q", "quit", "exit"}:
            print(f"\n  {GREEN}Goodbye! 👋{RESET}\n")
            break

        # ── 1: Summary table ──
        elif choice == "1":
            _print_summary_table(df)

        # ── 2: Grouped bar chart — all procedures, latest year ──
        elif choice == "2":
            out = _chart_path("procedure_comparison_latest.png")
            print(f"\n  {GREEN}Generating comparison chart…{RESET}")
            chart_procedure_comparison_latest(df, output_path=out)

        # ── 3: Line chart — trend for one procedure ──
        elif choice == "3":
            proc = _pick_procedure(df, preselected=args.procedure)
            if proc:
                out = _chart_path(f"trend_{_slugify(proc)}.png")
                print(f"\n  {GREEN}Generating trend chart for: {proc}{RESET}")
                chart_trend_for_procedure(df, proc, output_path=out)

        # ── 4: Regional horizontal bar chart ──
        elif choice == "4":
            proc = _pick_procedure(df, preselected=args.procedure)
            if proc:
                out = _chart_path(f"wrha_regions_{_slugify(proc)}.png")
                print(f"\n  {GREEN}Generating regional chart for: {proc}{RESET}")
                chart_wrha_vs_manitoba_regions(df, proc, output_path=out)

        # ── 5: Benchmark % line chart (Chart 4 — new) ──
        elif choice == "5":
            proc = _pick_procedure(df, preselected=args.procedure)
            if proc:
                out = _chart_path(f"benchmark_pct_{_slugify(proc)}.png")
                print(f"\n  {GREEN}Generating benchmark % chart for: {proc}{RESET}")
                chart_benchmark_trend(df, proc, output_path=out)

        # ── 6: Procedure detail view ──
        elif choice == "6":
            proc = _pick_procedure(df, preselected=args.procedure)
            if proc:
                _print_procedure_detail(df, proc)

        # ── 7: Export to CSV (new) ──
        elif choice == "7":
            print(f"\n  {GREEN}Exporting summary to CSV…{RESET}")
            _export_csv(df)

        # ── Invalid input ──
        else:
            print(f"\n  {RED}[!] Please choose 1–7, or Q.{RESET}")


if __name__ == "__main__":
    main()