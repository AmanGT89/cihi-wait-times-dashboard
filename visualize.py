# ============================================================
# visualize.py
# Canadian Hospital Wait Times Dashboard
# ------------------------------------------------------------
# This file creates four matplotlib charts:
#
#   Chart 1 — Grouped bar chart
#             Canada vs. Manitoba vs. WRHA, all procedures,
#             latest fiscal year. Includes 182-day benchmark line.
#
#   Chart 2 — Line chart
#             Canada vs. Manitoba trend over all years
#             for a user-selected procedure.
#             Includes COVID-19 pandemic shading (2020-2022).
#
#   Chart 3 — Horizontal bar chart
#             WRHA vs. other Manitoba regional health authorities
#             for a user-selected procedure.
#
#   Chart 4 — Line chart
#             % of patients meeting the 182-day benchmark
#             over all years — Canada vs. Manitoba.
#             Requires the real CIHI file (not mock data).
#
# All charts:
#   - Save automatically as PNG files in the charts/ folder
#   - Display in a window when a GUI backend is available (Qt5/Tk)
#   - Fall back gracefully to save-only in headless environments
# ============================================================

# --- Standard library ---
from __future__ import annotations
import textwrap    # wraps long procedure labels on the x-axis

# ============================================================
# DISPLAY BACKEND SETUP
# Forces TkAgg backend which works in WSL with python3-tk
# installed. Charts both save as PNG and open in a window.
# Falls back to Agg (save-only) if Tk is unavailable.
# ============================================================

import matplotlib
import os

# Clear any cached backend setting that might interfere
os.environ.pop("MPLBACKEND", None)

try:
    matplotlib.use("TkAgg")
    _BACKEND = "TkAgg"
except Exception:
    matplotlib.use("Agg")
    _BACKEND = "Agg"

# --- Third-party (imported after backend is set) ---
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches   # for custom legend entries
import pandas as pd

# --- Local ---
from load_data import (
    REGION_DISPLAY_NAMES,
    filter_by_procedure,
    filter_manitoba,
    filter_manitoba_region,
    filter_national,
    filter_wrha,
    latest_year,
    sort_fiscal_years,
)


# ============================================================
# DESIGN TOKENS
# All colours and style values in one place.
# Change them here to restyle every chart at once.
# ============================================================

CANADA_RED    = "#D52B1E"   # Canadian flag red
MANITOBA_BLUE = "#003F87"   # Manitoba provincial blue
WRHA_TEAL     = "#00897B"   # WRHA accent teal
SLATE_DARK    = "#607D8B"   # Prairie Mountain
SLATE_MID     = "#90A4AE"   # Interlake
SLATE_LIGHT   = "#B0BEC5"   # Northern
SLATE_SOFT    = "#78909C"   # Brandon
BENCHMARK_CLR = "#E67E22"   # Orange — used for benchmark reference lines

BACKGROUND    = "#F7F9FC"   # Soft off-white canvas background
GRID_COLOR    = "#A0AEC0"   # Subtle dashed grid lines
SPINE_COLOR   = "#CBD5E0"   # Axis border colour
TEXT_DARK     = "#1A202C"   # Chart title
TEXT_MID      = "#2D3748"   # Axis labels
TEXT_SOFT     = "#4A5568"   # Annotations and tick labels

# Apply background globally so every chart shares the same look
plt.rcParams["font.family"]      = "sans-serif"
plt.rcParams["font.sans-serif"]  = ["DejaVu Sans", "Arial", "Helvetica"]
plt.rcParams["figure.facecolor"] = BACKGROUND
plt.rcParams["axes.facecolor"]   = BACKGROUND


# ============================================================
# SHARED STYLE HELPER
# Applied to every chart axis for consistent formatting.
# ============================================================

def _style(ax: plt.Axes, title: str, xlabel: str, ylabel: str) -> None:
    """Apply consistent title, labels, grid, and spine styling to an axis."""
    ax.set_title(title, fontsize=14, fontweight="bold", pad=16, color=TEXT_DARK)
    ax.set_xlabel(xlabel, fontsize=11, labelpad=10, color=TEXT_MID)
    ax.set_ylabel(ylabel, fontsize=11, labelpad=10, color=TEXT_MID)
    ax.grid(True, linestyle="--", alpha=0.35, color=GRID_COLOR)
    ax.spines["top"].set_visible(False)     # cleaner look — remove top border
    ax.spines["right"].set_visible(False)   # remove right border
    ax.spines["left"].set_color(SPINE_COLOR)
    ax.spines["bottom"].set_color(SPINE_COLOR)
    ax.tick_params(colors=TEXT_SOFT, labelsize=9)
    ax.set_axisbelow(True)   # draw grid lines behind the bars


def _add_benchmark_line(ax: plt.Axes, value: float, label: str,
                         horizontal: bool = True) -> None:
    """
    Draw a dashed benchmark reference line on the chart.
    horizontal=True draws a horizontal line (for bar/line charts on y-axis).
    horizontal=False draws a vertical line (for horizontal bar charts on x-axis).
    """
    if horizontal:
        ax.axhline(value, color=BENCHMARK_CLR, linewidth=1.6,
                   linestyle="--", alpha=0.85, zorder=3)
        # Place label at the right edge of the plot
        ax.text(
            1.01, value, label,
            transform=ax.get_yaxis_transform(),
            fontsize=8, color=BENCHMARK_CLR,
            va="center", ha="left",
        )
    else:
        ax.axvline(value, color=BENCHMARK_CLR, linewidth=1.6,
                   linestyle="--", alpha=0.85, zorder=3)
        ax.text(
            value, 1.01, label,
            transform=ax.get_xaxis_transform(),
            fontsize=8, color=BENCHMARK_CLR,
            va="bottom", ha="center",
        )


def _show_or_save(fig: plt.Figure, output_path: str | None = None) -> None:
    """
    Always save the chart as a PNG file (so it's never lost),
    then attempt to display it in a window if a GUI backend is available.

    In WSL with Qt5 or Tk installed the window opens automatically.
    In headless environments (no display) the chart still saves correctly
    and a clear message tells the user where to find it.
    """
    fig.tight_layout()

    # ── Always save first — guaranteed regardless of display ──
    if output_path:
        fig.savefig(output_path, dpi=160, bbox_inches="tight")
        print(f"[OK] Chart saved: {output_path}")

    # ── Attempt to display in a window ──
    if _BACKEND == "Agg":
        # No GUI available — tell user where to find the PNG
        if output_path:
            print(f"[INFO] No display available in this environment.")
            print(f"       Open the chart at: {output_path}")
            print(f"       From WSL: explorer.exe \"{output_path}\"")
    else:
        # GUI backend available — show the window
        plt.show()

    plt.close(fig)


# ============================================================
# CHART 1 — Grouped bar chart
# Compares Canada, Manitoba, and WRHA side by side
# for every procedure in the latest fiscal year.
# ============================================================

def chart_procedure_comparison_latest(
    df: pd.DataFrame, output_path: str | None = None
) -> None:
    """
    Grouped bar chart: median wait times for all procedures
    — Canada vs. Manitoba vs. WRHA/Winnipeg — latest year only.

    Each group of three bars represents one procedure.
    Value labels appear on top of every bar.
    A 182-day benchmark line is drawn for reference.
    """
    year = latest_year(df)

    # Define the three geographic groups, their data, and their colours
    levels = [
        ("Canada",        filter_national(df), CANADA_RED),
        ("Manitoba",      filter_manitoba(df), MANITOBA_BLUE),
        ("WRHA/Winnipeg", filter_wrha(df),     WRHA_TEAL),
    ]

    # Build a combined DataFrame with mean wait per procedure per level
    rows = []
    for level_name, level_df, _ in levels:
        grouped = (
            level_df[level_df["fiscal_year"] == year]
            .groupby("procedure", as_index=False)["value"]
            .mean()
        )
        grouped["level"] = level_name
        rows.append(grouped)

    plot_df = pd.concat(rows, ignore_index=True)

    if plot_df.empty:
        print(f"[INFO] No data available for {year}.")
        return

    # Pivot so procedures are rows and levels are columns
    pivot      = plot_df.pivot(index="procedure", columns="level", values="value")
    pivot      = pivot.reindex(columns=[n for n, _, _ in levels])
    procedures = list(pivot.index)

    x     = range(len(procedures))   # x positions for each procedure group
    width = 0.25                     # width of each individual bar

    fig, ax = plt.subplots(figsize=(13, 7))

    # Draw one bar group per geographic level
    for idx, (level_name, _, color) in enumerate(levels):
        # Offset each level's bars left/centre/right within the group
        offsets = [p + (idx - 1) * width for p in x]
        values  = pivot[level_name]
        bars    = ax.bar(offsets, values, width=width,
                         label=level_name, color=color, alpha=0.90,
                         edgecolor="white", linewidth=0.5)

        # Add value label (e.g. "135") on top of each bar
        ax.bar_label(bars, padding=3, fontsize=8,
                     color=TEXT_MID, fontweight="semibold")

    # Wrap long procedure names so they don't overlap on the x-axis
    wrapped_labels = [textwrap.fill(p, width=14) for p in procedures]
    ax.set_xticks(list(x))
    ax.set_xticklabels(wrapped_labels, fontsize=9)

    # Leave headroom above bars for value labels
    max_val = plot_df["value"].max()
    ax.set_ylim(0, max_val * 1.18)

    # 182-day benchmark line (pan-Canadian standard for hip/knee replacement)
    _add_benchmark_line(ax, 182, "182-day\nbenchmark")

    ax.legend(frameon=True, facecolor=BACKGROUND, edgecolor="none",
              loc="upper right", fontsize=9)

    _style(
        ax,
        title=f"Median Wait Times by Procedure  ({year})\n"
              "Canada  ·  Manitoba  ·  WRHA / Winnipeg",
        xlabel="Priority Procedure",
        ylabel="Median Wait Time (Days)",
    )
    _show_or_save(fig, output_path)


# ============================================================
# CHART 2 — Line chart (trend over fiscal years)
# Shows how Canada and Manitoba compare over time
# for a single user-selected procedure.
# ============================================================

def chart_trend_for_procedure(
    df: pd.DataFrame, procedure: str, output_path: str | None = None
) -> None:
    """
    Line chart: Canada vs. Manitoba median wait time trend
    across all available fiscal years for one procedure.

    Each data point is labeled with its value.
    A 182-day benchmark line is included for context.
    """
    # Filter down to the chosen procedure only
    proc_df = filter_by_procedure(df, procedure)
    if proc_df.empty:
        print(f"[INFO] No records found for: {procedure!r}")
        return

    # Two lines: Canada (red solid) and Manitoba (blue dashed)
    series = [
        ("Canada",   filter_national(proc_df), CANADA_RED,    "o", "-"),
        ("Manitoba", filter_manitoba(proc_df), MANITOBA_BLUE, "s", "--"),
    ]

    fig, ax = plt.subplots(figsize=(12, 6))
    plotted = False

    for label, level_df, color, marker, linestyle in series:
        # Average across rows for each fiscal year
        trend = level_df.groupby("fiscal_year", as_index=False)["value"].mean()
        if trend.empty:
            continue

        # Sort years chronologically using the helper from load_data.py
        trend["fiscal_year"] = pd.Categorical(
            trend["fiscal_year"],
            categories=sort_fiscal_years(trend["fiscal_year"]),
            ordered=True,
        )
        trend = trend.sort_values("fiscal_year")
        plotted = True

        ax.plot(
            trend["fiscal_year"], trend["value"],
            marker=marker, markersize=6, linewidth=2.5,
            label=label, color=color, linestyle=linestyle,
        )

        # Label each data point — Canada above the line, Manitoba below
        offset_y = 9 if label == "Canada" else -16
        for _, row in trend.iterrows():
            ax.annotate(
                f"{int(row['value'])}d",
                xy=(row["fiscal_year"], row["value"]),
                xytext=(0, offset_y),
                textcoords="offset points",
                ha="center", fontsize=8,
                color=color, fontweight="bold",
            )

    if not plotted:
        print(f"[INFO] No Canada or Manitoba trend data for {procedure!r}.")
        plt.close(fig)
        return

    # Set y-axis range with breathing room for labels
    all_vals = pd.concat([
        filter_national(proc_df), filter_manitoba(proc_df)
    ])["value"].dropna()
    if not all_vals.empty:
        ax.set_ylim(all_vals.min() * 0.75, all_vals.max() * 1.22)

    # 182-day benchmark line
    _add_benchmark_line(ax, 182, "182-day benchmark")

    # ── COVID-19 pandemic shading ──
    # Shade the backlog years (2020-2021 and 2021-2022) in a soft red
    # to visually highlight the pandemic spike and recovery pattern.
    # Only applied when those years exist in the data.
    all_years = sort_fiscal_years(proc_df["fiscal_year"])
    if "2020-2021" in all_years and "2021-2022" in all_years:
        x_start = all_years.index("2020-2021")
        x_end   = all_years.index("2021-2022")
        ax.axvspan(x_start - 0.5, x_end + 0.5,
                   alpha=0.08, color="#D52B1E", zorder=0)
        ax.text(
            (x_start + x_end) / 2, ax.get_ylim()[1] * 0.97,
            "COVID-19\nbacklog",
            ha="center", va="top", fontsize=8,
            color="#D52B1E", alpha=0.7, style="italic",
        )

    ax.tick_params(axis="x", rotation=30)
    ax.legend(frameon=True, facecolor=BACKGROUND, edgecolor="none",
              loc="upper left", fontsize=9)

    _style(
        ax,
        title=f"Wait Time Trend: {procedure}\n"
              "Canada vs. Manitoba  (all available fiscal years)",
        xlabel="Fiscal Year",
        ylabel="Median Wait Time (Days)",
    )
    _show_or_save(fig, output_path)


# ============================================================
# CHART 3 — Horizontal bar chart (Manitoba regional comparison)
# Compares WRHA/Winnipeg against other Manitoba RHAs.
# If sub-provincial data is missing, shows an informational
# panel explaining why (e.g. CABG is centralized at WRHA).
# ============================================================

def chart_wrha_vs_manitoba_regions(
    df: pd.DataFrame, procedure: str, output_path: str | None = None
) -> None:
    """
    Horizontal bar chart: WRHA/Winnipeg vs. Prairie Mountain,
    Interlake, Northern, and Brandon for the latest fiscal year.

    Bars are sorted ascending so the longest wait is at the top.
    WRHA is highlighted in teal; other regions in slate tones.
    Falls back gracefully to an info panel if regional data is absent.
    """
    proc_df = filter_by_procedure(df, procedure)
    if proc_df.empty:
        print(f"[INFO] No records for: {procedure!r}")
        return

    year = latest_year(proc_df)

    # Colour each region distinctly; WRHA stands out in teal
    region_config = [
        ("wrha",           WRHA_TEAL),
        ("prairie_mountain", SLATE_DARK),
        ("interlake",      SLATE_MID),
        ("northern",       SLATE_LIGHT),
        ("brandon",        SLATE_SOFT),
    ]

    # Collect mean wait time for each region in the latest year
    rows = []
    for key, color in region_config:
        region_df = filter_manitoba_region(proc_df, key)
        region_df = region_df[region_df["fiscal_year"] == year]
        if region_df.empty:
            continue
        rows.append({
            "region": REGION_DISPLAY_NAMES[key],
            "value":  region_df["value"].mean(),
            "color":  color,
        })

    fig, ax = plt.subplots(figsize=(10, 6))

    # --- Fallback: not enough regional data ---
    if len(rows) < 2:
        ax.text(
            0.5, 0.5,
            f"Sub-provincial Manitoba data is not available\n"
            f"for  '{procedure}'  ({year}).\n\n"
            f"Specialized procedures such as CABG are centralized\n"
            f"at Winnipeg (WRHA) tertiary facilities.\n"
            f"Rural health authorities refer patients to WRHA\n"
            f"and do not report separate wait times for this procedure.",
            ha="center", va="center", fontsize=11,
            color=TEXT_SOFT, fontweight="semibold",
            transform=ax.transAxes,
            bbox=dict(facecolor="#EDF2F7", edgecolor=SPINE_COLOR,
                      boxstyle="round,pad=2.0", alpha=0.92),
        )
        ax.set_xticks([])
        ax.set_yticks([])
        _style(ax,
               title=f"Manitoba Regional Comparison: {procedure}  ({year})",
               xlabel="", ylabel="")
        _show_or_save(fig, output_path)
        return

    # --- Normal chart: sort bars ascending (shortest wait at bottom) ---
    plot_df = pd.DataFrame(rows).sort_values("value", ascending=True)

    bars = ax.barh(
        plot_df["region"], plot_df["value"],
        color=plot_df["color"].tolist(),
        height=0.55, alpha=0.90,
        edgecolor="white", linewidth=0.5,
    )

    # Value labels at the end of each bar
    ax.bar_label(bars, padding=6, fontsize=9.5,
                 fontweight="bold", color=TEXT_MID,
                 fmt="%.0f days")

    # Leave room for value labels beyond the longest bar
    ax.set_xlim(0, plot_df["value"].max() * 1.18)

    # 182-day benchmark vertical line
    _add_benchmark_line(ax, 182, "182-day benchmark", horizontal=False)

    # Custom legend: WRHA vs. other regions
    legend_elements = [
        mpatches.Patch(color=WRHA_TEAL,   label="WRHA / Winnipeg"),
        mpatches.Patch(color=SLATE_DARK,  label="Other Manitoba RHAs"),
    ]
    ax.legend(handles=legend_elements, fontsize=9,
              frameon=True, facecolor=BACKGROUND, edgecolor="none",
              loc="lower right")

    _style(
        ax,
        title=f"Manitoba Regional Comparison: {procedure}  ({year})\n"
              "WRHA / Winnipeg vs. Other Regional Health Authorities",
        xlabel="Median Wait Time (Days)",
        ylabel="Regional Health Authority (RHA)",
    )
    _show_or_save(fig, output_path)


# ============================================================
# CHART 4 — Line chart: % meeting 182-day benchmark over time
# Shows what share of patients received surgery within the
# pan-Canadian benchmark across all available fiscal years.
# Canada (red) and Manitoba (blue) are compared side by side.
# ============================================================

def chart_benchmark_trend(
    df: pd.DataFrame, procedure: str, output_path: str | None = None
) -> None:
    """
    Line chart: percentage of patients meeting the 182-day benchmark
    over all fiscal years — Canada vs. Manitoba — for one procedure.

    This chart answers: "Are waits getting better or worse over time?"
    A declining line = fewer patients treated on time (worsening backlog).
    A rising line = system recovery and improved access.

    Note: this chart requires a '% meeting benchmark' column in the data.
    If that column is absent (e.g. in mock data), a clear message is shown.
    """
    from load_data import COL_BENCHMARK_OPTIONAL   # imported here to avoid circular issues

    proc_df = filter_by_procedure(df, procedure)
    if proc_df.empty:
        print(f"[INFO] No records for: {procedure!r}")
        return

    # Check whether benchmark data exists in this dataset
    if "benchmark_pct" not in proc_df.columns:
        print(
            f"[INFO] Chart 4 requires a '% meeting benchmark' column.\n"
            f"       This column is present in the real CIHI XLSX but not in mock data.\n"
            f"       Download the real file and re-run to see this chart."
        )
        return

    series = [
        ("Canada",   filter_national(proc_df), CANADA_RED,    "o", "-"),
        ("Manitoba", filter_manitoba(proc_df), MANITOBA_BLUE, "s", "--"),
    ]

    fig, ax = plt.subplots(figsize=(12, 6))
    plotted = False

    for label, level_df, color, marker, linestyle in series:
        # Average benchmark % per fiscal year
        trend = (
            level_df.groupby("fiscal_year", as_index=False)["benchmark_pct"]
            .mean()
        )
        if trend.empty or trend["benchmark_pct"].isna().all():
            continue

        # Sort years chronologically
        trend["fiscal_year"] = pd.Categorical(
            trend["fiscal_year"],
            categories=sort_fiscal_years(trend["fiscal_year"]),
            ordered=True,
        )
        trend = trend.sort_values("fiscal_year")
        plotted = True

        ax.plot(
            trend["fiscal_year"], trend["benchmark_pct"],
            marker=marker, markersize=6, linewidth=2.5,
            label=label, color=color, linestyle=linestyle,
        )

        # Label each point with its percentage value
        offset_y = 8 if label == "Canada" else -16
        for _, row in trend.iterrows():
            if not pd.isna(row["benchmark_pct"]):
                ax.annotate(
                    f"{row['benchmark_pct']:.0f}%",
                    xy=(row["fiscal_year"], row["benchmark_pct"]),
                    xytext=(0, offset_y),
                    textcoords="offset points",
                    ha="center", fontsize=8,
                    color=color, fontweight="bold",
                )

    if not plotted:
        print(f"[INFO] No benchmark trend data found for {procedure!r}.")
        plt.close(fig)
        return

    # Y-axis: percentages from 0-100
    ax.set_ylim(0, 110)
    ax.yaxis.set_major_formatter(
        plt.FuncFormatter(lambda x, _: f"{x:.0f}%")
    )

    # 100% reference line — the ideal target
    _add_benchmark_line(ax, 100, "100% target")

    ax.tick_params(axis="x", rotation=30)
    ax.legend(frameon=True, facecolor=BACKGROUND, edgecolor="none",
              loc="lower left", fontsize=9)

    _style(
        ax,
        title=f"% Patients Meeting 182-Day Benchmark: {procedure}\n"
              "Canada vs. Manitoba  (all available fiscal years)",
        xlabel="Fiscal Year",
        ylabel="% Meeting 182-Day Benchmark",
    )
    _show_or_save(fig, output_path)
