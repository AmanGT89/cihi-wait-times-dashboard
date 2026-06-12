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
#   3. Chart: Trend         (one procedure, all years) + COVID annotation
#   4. Chart: MB Regions    (WRHA vs. other RHAs)
#   5. Chart: Benchmark %   (% meeting 182-day standard over time)
#   6. Procedure detail     (stats + trend for one procedure)
#   7. Export to CSV        (save summary table as a CSV file)
#   8. Manitoba Gap KPI     (MB vs. Canada % difference, all procedures)
#   9. RHA Rankings         (Manitoba regions ranked by wait time)
#   K. Key Insights         (auto-generated plain-English analysis)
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
# MENU OPTION 8 — Manitoba Gap KPI
# Shows how much longer Manitoba waits compared to Canada
# for every procedure in the latest fiscal year.
# This is the single most useful KPI for a WRHA/Shared Health
# audience — it quantifies the provincial gap in plain numbers.
# ============================================================

def _print_manitoba_gap(df: pd.DataFrame) -> None:
    """Print the Manitoba vs. Canada percentage gap for all procedures."""
    year     = latest_year(df)
    yr_df    = df[df["fiscal_year"] == year]
    national = filter_national(yr_df)
    manitoba = filter_manitoba(yr_df)
    procs    = available_procedures(df)

    title = f"MANITOBA GAP vs. CANADA  |  {year}"
    sep   = "─" * 72
    print(f"\n{BOLD}{BLUE}  {sep}{RESET}")
    print(f"{BOLD}{BLUE}  {title}{RESET}")
    print(f"{BOLD}{BLUE}  How much longer Manitoba waits vs. the national average{RESET}")
    print(f"{BOLD}{BLUE}  {sep}{RESET}")
    print(
        f"  {BOLD}{'Procedure':<38}{RESET}  "
        f"{BOLD}{RED}{'Canada':>10}{RESET}  "
        f"{BOLD}{BLUE}{'Manitoba':>10}{RESET}  "
        f"{BOLD}{YELLOW}{'Gap':>10}{RESET}"
    )
    print(f"  {'─'*38}  {'─'*10}  {'─'*10}  {'─'*10}")

    for proc in procs:
        can_val = national[national["procedure"] == proc]["value"].mean()
        mb_val  = manitoba[manitoba["procedure"] == proc]["value"].mean()

        if pd.isna(can_val) or pd.isna(mb_val) or can_val == 0:
            continue

        gap_pct = ((mb_val - can_val) / can_val) * 100
        gap_days = mb_val - can_val

        # Colour the gap: red if over 20%, yellow if 10-20%, green if under 10%
        if gap_pct >= 20:
            gap_color = RED
        elif gap_pct >= 10:
            gap_color = YELLOW
        else:
            gap_color = GREEN

        print(
            f"  {BOLD}{proc:<38}{RESET}  "
            f"{RED}{can_val:>8.0f} days{RESET}  "
            f"{BLUE}{mb_val:>8.0f} days{RESET}  "
            f"{gap_color}+{gap_pct:.1f}% (+{gap_days:.0f}d){RESET}"
        )

    print(f"  {'─'*38}  {'─'*10}  {'─'*10}  {'─'*10}")
    print(f"  {GRAY}Positive % = Manitoba waits longer than Canada{RESET}\n")


# ============================================================
# MENU OPTION 9 — RHA Rankings
# Ranks all Manitoba regional health authorities by median
# wait time for a user-selected procedure in the latest year.
# Helps identify which regions have the longest backlogs.
# ============================================================

def _print_rha_rankings(df: pd.DataFrame, procedure: str) -> None:
    """Rank Manitoba RHAs by median wait time for one procedure."""
    year     = latest_year(df)
    proc_df  = filter_by_procedure(df, procedure)
    yr_df    = proc_df[proc_df["fiscal_year"] == year]

    # All Manitoba regional health authorities
    rha_keys = ["wrha", "prairie_mountain", "interlake", "northern", "brandon"]

    from load_data import filter_manitoba_region, REGION_DISPLAY_NAMES

    rows = []
    for key in rha_keys:
        sub = filter_manitoba_region(yr_df, key)
        if sub.empty:
            continue
        val = sub["value"].mean()
        if not pd.isna(val):
            rows.append({
                "region": REGION_DISPLAY_NAMES[key],
                "value":  val,
                "key":    key,
            })

    # Also include Manitoba provincial and Canada national for context
    mb_val  = filter_manitoba(yr_df)["value"].mean()
    can_val = filter_national(yr_df)["value"].mean()

    if not rows:
        print(f"\n  {YELLOW}[INFO] No sub-provincial RHA data for {procedure!r}.{RESET}\n")
        return

    # Sort by wait time descending (longest wait = rank 1)
    rows.sort(key=lambda r: r["value"], reverse=True)

    title = f"MANITOBA RHA RANKINGS: {procedure.upper()}  |  {year}"
    sep   = "─" * 60
    print(f"\n{BOLD}{BLUE}  {sep}{RESET}")
    print(f"{BOLD}{BLUE}  {title}{RESET}")
    print(f"{BOLD}{BLUE}  Ranked by median wait time (longest first){RESET}")
    print(f"{BOLD}{BLUE}  {sep}{RESET}")
    print(f"  {BOLD}{'Rank':<6}{'Region':<32}{'Wait Time':>12}{'vs MB Avg':>12}{RESET}")
    print(f"  {'─'*6}{'─'*32}{'─'*12}{'─'*12}")

    for rank, row in enumerate(rows, 1):
        val      = row["value"]
        vs_mb    = val - mb_val if not pd.isna(mb_val) else 0
        sign     = "+" if vs_mb >= 0 else ""
        color    = TEAL if row["key"] == "wrha" else BLUE
        vs_color = RED if vs_mb > 0 else GREEN

        print(
            f"  {BOLD}{rank:<6}{RESET}"
            f"{color}{row['region']:<32}{RESET}"
            f"{val:>10.0f}d  "
            f"{vs_color}{sign}{vs_mb:>+.0f}d{RESET}"
        )

    print(f"  {'─'*6}{'─'*32}{'─'*12}{'─'*12}")
    if not pd.isna(mb_val):
        print(f"  {'':6}{'Manitoba Provincial Avg':<32}{mb_val:>10.0f}d")
    if not pd.isna(can_val):
        print(f"  {'':6}{'Canada National Avg':<32}{can_val:>10.0f}d")
    print()


# ============================================================
# MENU OPTION K — Auto-generated Key Insights
# Reads the data and generates a short plain-English summary
# of the most important findings automatically.
# This is what a healthcare analyst would write in a briefing
# note — the dashboard generates it from the numbers directly.
# ============================================================

def _print_key_insights(df: pd.DataFrame) -> None:
    """Auto-generate a Key Insights summary from the data."""
    year     = latest_year(df)
    yr_df    = df[df["fiscal_year"] == year]
    national = filter_national(yr_df)
    manitoba = filter_manitoba(yr_df)
    procs    = available_procedures(df)

    # ── Find worst and best procedures for Manitoba ──
    gaps = []
    for proc in procs:
        can_val = national[national["procedure"] == proc]["value"].mean()
        mb_val  = manitoba[manitoba["procedure"] == proc]["value"].mean()
        if pd.isna(can_val) or pd.isna(mb_val) or can_val == 0:
            continue
        gap_pct  = ((mb_val - can_val) / can_val) * 100
        gaps.append((proc, can_val, mb_val, gap_pct))

    gaps.sort(key=lambda x: x[3], reverse=True)   # sort by gap descending
    worst_proc, worst_can, worst_mb, worst_gap = gaps[0]
    best_proc,  best_can,  best_mb,  best_gap  = gaps[-1]

    # ── Check benchmark status for Hip and Knee ──
    def mb_vs_benchmark(proc: str) -> tuple[float, str]:
        val = manitoba[manitoba["procedure"] == proc]["value"].mean()
        status = "within benchmark ✅" if val <= 182 else "exceeds benchmark ⚠️"
        return val, status

    hip_val,  hip_status  = mb_vs_benchmark("Hip Replacement")
    knee_val, knee_status = mb_vs_benchmark("Knee Replacement")

    # ── Find COVID peak year ──
    hip_all = filter_by_procedure(df, "Hip Replacement")
    mb_hip  = filter_manitoba(hip_all)
    peak_row = mb_hip.loc[mb_hip["value"].idxmax()]
    peak_year = peak_row["fiscal_year"]
    peak_val  = peak_row["value"]

    # ── Find worst MB region ──
    from load_data import filter_manitoba_region, REGION_DISPLAY_NAMES
    rha_keys = ["wrha", "prairie_mountain", "interlake", "northern", "brandon"]
    hip_yr = filter_by_procedure(yr_df, "Hip Replacement")
    rha_vals = []
    for key in rha_keys:
        sub = filter_manitoba_region(hip_yr, key)
        if not sub.empty:
            val = sub["value"].mean()
            if not pd.isna(val):
                rha_vals.append((REGION_DISPLAY_NAMES[key], val))
    rha_vals.sort(key=lambda x: x[1], reverse=True)

    # ── Print insights ──
    title = f"KEY INSIGHTS  |  {year}  |  Auto-Generated"
    sep   = "─" * 72
    print(f"\n{BOLD}{BLUE}  {sep}{RESET}")
    print(f"{BOLD}{BLUE}  {title}{RESET}")
    print(f"{BOLD}{BLUE}  {sep}{RESET}\n")

    print(f"  {BOLD}{YELLOW}📊 Provincial Gap{RESET}")
    print(f"  Manitoba wait times are consistently longer than the national")
    print(f"  average across all procedures. The widest gap is {worst_proc}")
    print(f"  where Manitoba ({worst_mb:.0f}d) is {BOLD}{RED}{worst_gap:+.1f}%{RESET} longer than Canada ({worst_can:.0f}d).")
    print(f"  The smallest gap is {best_proc} at {BOLD}{GREEN}{best_gap:+.1f}%{RESET}.\n")

    print(f"  {BOLD}{YELLOW}🎯 Benchmark Status{RESET}")
    print(f"  Hip Replacement:  Manitoba = {hip_val:.0f} days — {hip_status}")
    print(f"  Knee Replacement: Manitoba = {knee_val:.0f} days — {knee_status}\n")

    print(f"  {BOLD}{YELLOW}📈 COVID-19 Backlog{RESET}")
    print(f"  Manitoba Hip Replacement peaked at {BOLD}{RED}{peak_val:.0f} days{RESET} in {peak_year},")
    print(f"  compared to {mb_hip[mb_hip['fiscal_year']=='2018-2019']['value'].mean():.0f}d pre-pandemic (2018-2019).")
    print(f"  Recovery is underway but wait times have not yet returned")
    print(f"  to pre-pandemic levels as of {year}.\n")

    if rha_vals:
        worst_rha, worst_rha_val = rha_vals[0]
        best_rha,  best_rha_val  = rha_vals[-1]
        print(f"  {BOLD}{YELLOW}🗺️  Regional Variation (Hip Replacement){RESET}")
        print(f"  Longest wait: {BOLD}{RED}{worst_rha}{RESET} at {worst_rha_val:.0f} days")
        print(f"  Shortest wait: {BOLD}{GREEN}{best_rha}{RESET} at {best_rha_val:.0f} days")
        print(f"  Regional spread: {worst_rha_val - best_rha_val:.0f} days between highest and lowest.\n")

    print(f"  {GRAY}─ Generated automatically from CIHI data ─{RESET}\n")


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
  {BOLD}8{RESET}  Manitoba Gap KPI    (MB vs. Canada % difference)
  {BOLD}9{RESET}  RHA Rankings        (Manitoba regions ranked by wait)
  {BOLD}K{RESET}  Key Insights        (auto-generated analysis)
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

        # ── 8: Manitoba Gap KPI ──
        elif choice == "8":
            _print_manitoba_gap(df)

        # ── 9: RHA Rankings ──
        elif choice == "9":
            proc = _pick_procedure(df, preselected=args.procedure)
            if proc:
                _print_rha_rankings(df, proc)

        # ── K: Key Insights ──
        elif choice == "k":
            _print_key_insights(df)

        # ── Invalid input ──
        else:
            print(f"\n  {RED}[!] Please choose 1–9, K, or Q.{RESET}")


if __name__ == "__main__":
    main()
