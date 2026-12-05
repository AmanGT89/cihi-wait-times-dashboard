# 🏥 Canadian Hospital Wait Times Dashboard

An interactive Python terminal dashboard analyzing Canadian hospital wait times
for priority medical procedures across three geographic levels:

| Level | What it shows |
|---|---|
| 🇨🇦 **National** | Canada-wide average (pan-Canadian benchmark) |
| 🌾 **Provincial** | Manitoba vs. Canada |
| 🏙️ **Regional** | Winnipeg / WRHA vs. other Manitoba health authorities |

> ## ⚠️ Correction notice (December 2026)
>
> **The results shown by this dashboard are based on modelled (mock) data, not
> real CIHI data.** The original submission said the dashboard "uses real CIHI
> public data" and that its numbers had been validated against CIHI. Both
> statements were wrong, and I am correcting them here rather than rewriting
> the project's history.
>
> **What happened.** I did download the real CIHI table, but it was saved in a
> different project folder. When `data/cihi_wait_times.xlsx` was missing,
> `load_data.py` silently generated a mock dataset under that same file name,
> and every later run, chart and finding used it. The commit that added this
> file (`e6c5a3f`, "Add real CIHI data…") therefore added mock data. The
> "6 of 6 exact match" in `validation/VALIDATION.md` was circular: the
> "real CIHI" column compared the mock output with itself (the real table
> has no 2024-2025 period at all), so it proved nothing.
>
> **How it was found.** In December 2026, while doing my Stanford *Probability
> for AI* final project, I reviewed this repository with the help of Claude
> (Anthropic's AI assistant). We confirmed that the data file is identical,
> cell for cell, to the output of `_generate_mock_excel()`. I then ran this
> dashboard's own analysis functions (summary table, Manitoba Gap KPI, RHA
> rankings, Key Insights) on the real CIHI table, *Wait Times for Priority
> Procedures, by Province and Canada, 2008 to 2024* (Table 1, median wait,
> April–September periods), and compared the results like for like.
>
> ### What changes with real data (latest period: April–September 2024)
>
> | Finding in this dashboard | Mock (as shipped) | Real CIHI data | Verdict |
> |---|---|---|---|
> | Manitoba waits longer than Canada | All 6 procedures | 5 of 6; CABG about equal (8 vs 8 days) | ✅ Mostly holds |
> | Size of the Manitoba gap | +18% to +26%, all procedures | +2% to +247% | ❌ Badly understated |
> | Knee replacement gap | +29 days (168 vs 139) | +92 days (243 vs 151) | ❌ About 3× larger |
> | Widest gap | CT Scan, +26% | CT Scan, +247% (55 vs 16 days) | ⚠️ Same procedure, about 10× the size |
> | Knee vs 182-day benchmark | "within benchmark" | 243 days, exceeds | ❌ Reverses |
> | Hip vs 182-day benchmark | "within benchmark" (144 d) | "within" by median (175 d), yet only 54% of patients were treated within 182 days | ❌ Wrong test (see below) |
> | Manitoba hip COVID peak | 181 days, 2021-22 | 217 days, 2022 | ⚠️ Changes |
> | "Not yet back to pre-pandemic levels" | 144 d vs 134 d | False: 2024 (175 d) is below 2018 (186 d) | ❌ Reverses |
> | Longest regional hip wait | Winnipeg (149 d) | Prairie Mountain (278 d); Winnipeg (178 d) shortest of those reported | ❌ Reverses |
> | Regional spread, hip | 22 days | 100 days | ❌ About 5× larger |
> | Regions ranked | 5, including Brandon | Brandon no longer exists (merged into Prairie Mountain, 2012); Southern Health has no key in the code; Interlake and Northern have no 2024 hip data in the table | ❌ Ranking invalid |
> | Winnipeg values for CT, MRI, cataract, CABG | Shown | Not reported regionally by CIHI | ❌ Values did not exist |
>
> Real-data figures come from CIHI's table; fiscal years in the mock and
> April–September periods in the real data do not line up exactly, so small
> differences of a few days are not meaningful. The large ones are.
>
> ### Problems in the code itself (true even with perfect data)
>
> 1. **Silent fallback.** The loader creates mock data instead of stopping
>    when the real file is missing. This caused the whole issue.
> 2. **It cannot read the real CIHI file.** It reads the first sheet
>    ("Instructions" in the real workbook), never filters the `Metric` column
>    (so it would average median days, 90th-percentile days, patient volumes
>    and percentages together), sorts years by their last four digits
>    (so "2023Q3Q4" would count as the latest year), and matches regions by
>    substring (so "northern" also picks up BC's Northern Health).
> 3. **Wrong benchmark test.** Key Insights calls a procedure "within
>    benchmark" when the *median* wait is under 182 days. The pan-Canadian
>    benchmark measures the *share of patients* treated within 182 days, so a
>    median under 182 can still leave nearly half of patients waiting longer.
> 4. **Hard-coded conclusions.** The "recovery is underway / not yet back to
>    pre-pandemic levels" sentence is fixed text, printed whatever the data say.
>
> ### Status
>
> - Treat every number, chart and insight below as **illustrative only**.
> - The code is unchanged in this commit; fixing the loader for CIHI's real
>   long-format table is planned. My follow-up analysis on the real data,
>   including a pre-registered prediction and calibration check, is my
>   Stanford *Probability for AI* final project.
> - `validation/VALIDATION.md` has been marked as withdrawn.
>
> The original text below is kept as submitted, with inline corrections
> marked **[Corrected]**.

---

Built as a **Stanford Code in Place final project** and designed as a portfolio
piece for a healthcare data analytics career in Winnipeg, Manitoba.

---

## 📌 Motivation

Hospital wait times for priority procedures — hip and knee replacement, cataract
surgery, cardiac care, and diagnostic imaging — are a defining challenge in
Canadian healthcare. Comparing local (Winnipeg/WRHA) and provincial (Manitoba)
performance against the national benchmark tells a richer, more actionable story
than any single number alone.

> **On honest labeling:** Winnipeg data is labeled as **WRHA (Winnipeg Regional
> Health Authority)** throughout, which is how CIHI natively collects and
> reports sub-provincial data.

---

## ✨ Features

- ~~Uses real CIHI public data~~ **[Corrected]** Designed to use CIHI public data, but every result in this repo was produced from mock data (see the correction notice above)
- **Auto-generates mock data** as a fallback if the file is not present.
  **[Corrected]** This silent fallback is what caused the mock data to be
  mistaken for real data; it should stop with an error instead
- Configurable column aliases. **[Corrected]** These do not handle CIHI's real long-format table (see the correction notice)
- Four publication-quality matplotlib charts with consistent colour styling
- ANSI-coloured terminal menu with Unicode summary tables
- All charts saved as PNG files in a `charts/` folder
- CSV export of the full summary table to an `exports/` folder
- `--procedure` command-line argument for power users to skip the picker menu
- Graceful handling of missing sub-provincial data (e.g. centralized procedures)

---

## 📊 Dashboard Menu

```
  MAIN MENU
  ──────────────────────────────────────────────────────
  1  Summary table       (all 3 geographic levels)
  2  Chart: Comparison   (all procedures, latest year)
  3  Chart: Trend        (one procedure, all years)
  4  Chart: MB Regions   (WRHA vs. other RHAs)
  5  Chart: Benchmark %  (% meeting 182-day standard)
  6  Procedure detail    (stats + trend summary)
  7  Export to CSV       (save summary to exports/)
  8  Manitoba Gap KPI    (MB vs. Canada % difference)
  9  RHA Rankings        (Manitoba regions ranked by wait)
  K  Key Insights        (auto-generated analysis)
  Q  Quit
  ──────────────────────────────────────────────────────
```

---

## 📈 Charts

### Chart 1 — Procedure Comparison (Latest Year)
Grouped bar chart: Canada vs. Manitoba vs. WRHA/Winnipeg across all procedures
in the most recent fiscal year. Includes the 182-day pan-Canadian benchmark
reference line. Values labeled on every bar.

### Chart 2 — Trend Over Years
Line chart: Canada vs. Manitoba median wait time across all available fiscal
years for a user-selected procedure. Each data point is labeled. Includes the
182-day benchmark line.

### Chart 3 — Manitoba Regional Comparison
Horizontal bar chart: WRHA/Winnipeg vs. Prairie Mountain, Interlake, Northern,
and Brandon RHAs for a user-selected procedure. Renders a graceful informational
panel when sub-provincial data is unavailable (e.g. CABG is centralized at WRHA).

### Chart 4 — Benchmark % Over Time
Line chart: percentage of patients receiving care within the 182-day benchmark
across all fiscal years — Canada vs. Manitoba. Shows whether access is improving
or worsening over time. Requires the real CIHI file (not available in mock data).
**[Corrected]** This chart never worked: `load_data.py` does not carry a
benchmark column through, and the real file cannot be loaded as written.

---

## 🗂️ Project Structure

```
Canada_Hospital_Times_CIP/
├── data/
│   └── cihi_wait_times.xlsx   ← auto-generated mock (see correction notice)
├── charts/                    ← PNG chart outputs (auto-created on first run)
├── exports/                   ← CSV exports (auto-created on first run)
├── load_data.py               ← data loading, cleaning, and filtering
├── visualize.py               ← four matplotlib charts
├── main.py                    ← interactive terminal menu (run this)
├── .gitignore                 ← excludes venv, cache, and generated files
└── README.md                  ← this file
```

---

## 🚀 Getting Started

### Step 1 — Get the real CIHI data (recommended)

Download the free public XLSX directly from CIHI:

```
https://www.cihi.ca/sites/default/files/document/wait-times-priority-procedures-in-canada-data-tables-en.xlsx
```

Save it as `data/cihi_wait_times.xlsx` inside the project folder.

> **No file? No problem.** If you skip this step, the dashboard automatically
> generates a realistic mock dataset on first run.
>
> **[Corrected]** The current loader cannot read the real CIHI table, so this
> step does not work as written. The bundled `data/cihi_wait_times.xlsx` is mock data.

### Step 2 — Install dependencies

```bash
pip install pandas openpyxl matplotlib numpy
```

| Library | Purpose |
|---|---|
| `pandas` | Loads, cleans, and filters the CIHI Excel data |
| `openpyxl` | Reads and writes `.xlsx` Excel files |
| `matplotlib` | Generates the four charts and saves them as PNG files |
| `numpy` | Powers the mock data generator (random numbers, math) |

### Step 3 — Run the dashboard

```bash
python3 main.py
```

To skip the procedure picker for chart and detail options:

```bash
python3 main.py --procedure "Hip Replacement"
```

---

## 🔧 Configuration

If your CIHI file uses different column names, update `COLUMN_ALIASES` in
`load_data.py`:

```python
COLUMN_ALIASES = {
    "procedure": ["procedure", "indicator", "surgery", "treatment"],
    "year":      ["fiscal year", "year", "reporting year"],
    "geography": ["geography", "region", "province/territory", "health region"],
    "value":     ["value", "percent", "median", "wait time", "result"],
}
```

On first run, the dashboard prints all unique region and procedure names found
in your file — use these to verify or update `REGION_LABELS` if needed.

---

## 🛠️ Troubleshooting

| Problem | Fix |
|---|---|
| `FileNotFoundError` | File auto-generates on first run — or check the path when prompted |
| `KeyError` on a column | Update `COLUMN_ALIASES` in `load_data.py` |
| Empty regional chart | CIHI file may lack sub-provincial MB data; try another procedure |
| Chart window doesn't open | Expected in WSL — charts still save as PNG in `charts/` |
| ANSI colours not showing | Use Windows Terminal or PowerShell 7+ instead of CMD |

---

## 🏛️ Data Source

**Canadian Institute for Health Information (CIHI)**
*Wait Times for Priority Procedures in Canada — Data Tables*
- Download: https://www.cihi.ca/sites/default/files/document/wait-times-priority-procedures-in-canada-data-tables-en.xlsx
- Series page: https://www.cihi.ca/en/wait-times-for-priority-procedures-in-canada-series

Procedures covered: Hip Replacement · Knee Replacement · Cataract Surgery ·
Coronary Artery Bypass Graft (CABG) · MRI Scan · CT Scan

**Pan-Canadian benchmark** for Hip and Knee Replacement: **182 days (26 weeks)**,
established by federal, provincial, and territorial governments.

This data is publicly available and free to use. No registration required.

**[Corrected]** The values in this repository were not taken from this source.
They were produced by the mock generator in `load_data.py`.

---

## 🔒 Privacy & Security

There is **no sensitive information** in this repository:

- No API keys, passwords, or credentials
- No patient-level data — only aggregated public statistics published by CIHI
- The mock-generated dataset contains no real patient information
- `.gitignore` excludes virtual environments, IDE files, and `__pycache__`

---

## 💼 Portfolio Notes

This project demonstrates:

- ~~Practical `pandas` data cleaning from a real public-sector XLSX source~~
  **[Corrected]** The loader was written for CIHI data but was only ever run on mock data
- ~~Configurable column detection tolerating schema changes across data releases~~
  **[Corrected]** Not tested against a real CIHI release
- Separation of concerns: data layer (`load_data.py`), visualization layer
  (`visualize.py`), and user interface layer (`main.py`)
- Consistent chart styling with a cohesive design system
- Defensive handling of incomplete regional data
- ANSI-colored terminal UI with Unicode table formatting
- Domain knowledge of Canadian healthcare data and Manitoba health system structure
  **[Corrected]** The region list includes Brandon (merged into Prairie Mountain in 2012)
  and omits Southern Health
- **Added December 2026:** finding, documenting and correcting my own data-validation error

---

## 🗺️ Future Enhancements

- [ ] Streamlit web dashboard version with interactive dropdown slicers
- [ ] Plotly charts with hover tooltips replacing static matplotlib PNGs
- [ ] Predictive trend forecasting using `statsmodels`
- [ ] Extend to additional provinces for cross-provincial comparison
- [ ] Automated CIHI data download on startup
- [ ] **Priority:** rewrite `load_data.py` for CIHI's real long-format table and
      remove the silent mock fallback
- [ ] Fix the benchmark test to use % of patients treated within 182 days

---

## 🙏 Acknowledgments

This project was built with the assistance of
[Claude](https://claude.ai) (Anthropic's AI assistant),
which helped with project architecture, code structure,
chart styling, SQL equivalents, and iterative debugging
throughout the development process.

All domain knowledge, healthcare context, design decisions,
and final implementation choices are my own.

The December 2026 review that found the mock-data error, and the
like-for-like comparison with real CIHI data in the correction notice,
were also done with Claude's help. The responsibility for the original
error, and for this correction, is mine.

---

## 👤 Author

**Aman**
Healthcare Data Analytics | Winnipeg, Manitoba
Stanford Code in Place · 2026

---

## 📄 License

Open source under the [MIT License](LICENSE).
Mock data is generated for demonstration purposes only, and all results
in this repository are based on it (see the correction notice).
Real data sourced from CIHI is subject to
[CIHI's terms of use](https://www.cihi.ca/en/about-cihi/privacy-and-security).
