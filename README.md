# 🏥 Canadian Hospital Wait Times Dashboard

An interactive Python terminal dashboard analyzing Canadian hospital wait times
for priority medical procedures across three geographic levels:

| Level | What it shows |
|---|---|
| 🇨🇦 **National** | Canada-wide average (pan-Canadian benchmark) |
| 🌾 **Provincial** | Manitoba vs. Canada |
| 🏙️ **Regional** | Winnipeg / WRHA vs. other Manitoba health authorities |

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

- **Uses real CIHI public data** (free download, link below)
- **Auto-generates mock data** as a fallback if the file is not present —
  so the dashboard always runs without errors
- Configurable column aliases — tolerates CIHI schema changes across annual releases
- Three publication-quality matplotlib charts with consistent colour styling
- ANSI-coloured terminal menu with Unicode summary tables
- All charts saved as PNG files in a `charts/` folder
- Graceful handling of missing sub-provincial data (e.g. centralized procedures)

---

## 📊 Dashboard Menu

```
  MAIN MENU
  ──────────────────────────────────────────────────
  1  Summary table      (all 3 geographic levels)
  2  Chart: Comparison  (all procedures, latest year)
  3  Chart: Trend       (one procedure, all years)
  4  Chart: MB Regions  (WRHA vs. other RHAs)
  5  Procedure detail   (stats + trend for one procedure)
  Q  Quit
  ──────────────────────────────────────────────────
```

---

## 📈 Charts

### Chart 1 — Procedure Comparison (Latest Year)
Grouped bar chart: Canada vs. Manitoba vs. WRHA/Winnipeg across all procedures.
Includes the 182-day pan-Canadian benchmark reference line.
Values labeled on every bar.

### Chart 2 — Trend Over Years
Line chart: Canada vs. Manitoba median wait time across all available fiscal
years for a user-selected procedure. Each point is labeled. Includes the
182-day benchmark line.

### Chart 3 — Manitoba Regional Comparison
Horizontal bar chart: WRHA/Winnipeg vs. Prairie Mountain, Interlake, Northern,
and Brandon RHAs for a user-selected procedure. Renders a graceful informational
panel when sub-provincial data is unavailable (e.g. CABG is centralized at WRHA).

---

## 🗂️ Project Structure

```
Canadian_Hospital_Times/
├── data/
│   └── cihi_wait_times.xlsx   ← real CIHI file, or auto-generated mock
├── charts/                    ← PNG chart outputs (auto-created on first run)
├── load_data.py               ← data loading, cleaning, and filtering
├── visualize.py               ← three matplotlib charts
├── main.py                    ← interactive terminal menu (run this)
├── .gitignore                 ← excludes venv, cache, IDE files from GitHub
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

### Step 2 — Install dependencies

```bash
pip install pandas openpyxl matplotlib numpy
```

### Step 3 — Run the dashboard

```bash
python main.py
```

**Windows PowerShell:**
```powershell
cd "C:\Users\<you>\data-project\Canadian_Hospital_Times"
python main.py
```

**WSL Ubuntu:**
```bash
cd /mnt/c/Users/<you>/data-project/Canadian_Hospital_Times
python3 main.py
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
| Chart window doesn't open (WSL) | Run from Windows PowerShell instead |
| ANSI colours not showing (Windows CMD) | Use Windows Terminal or PowerShell 7+ |

---

## 🏛️ Data Source

**Canadian Institute for Health Information (CIHI)**
*Wait Times for Priority Procedures in Canada — Data Tables*
- Download: https://www.cihi.ca/sites/default/files/document/wait-times-priority-procedures-in-canada-data-tables-en.xlsx
- Series page: https://www.cihi.ca/en/wait-times-for-priority-procedures-in-canada-series

Procedures covered: Hip Replacement · Knee Replacement · Cataract Surgery ·
Hip Fracture Repair · Cancer Surgery · Radiation Therapy · Cardiac Care ·
MRI/CT Diagnostic Imaging

**Pan-Canadian benchmark** for Hip and Knee Replacement: **182 days (26 weeks)**,
established by federal, provincial, and territorial governments.

This data is publicly available and free to use. No registration required.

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

- Practical `pandas` data cleaning from a real public-sector XLSX source
- Configurable column detection tolerating schema changes across data releases
- Separation of concerns: data layer (`load_data.py`), visualization layer
  (`visualize.py`), and user interface layer (`main.py`)
- Consistent chart styling with a cohesive design system
- Defensive handling of incomplete regional data
- ANSI-colored terminal UI with Unicode table formatting
- Domain knowledge of Canadian healthcare data and Manitoba health system structure

---

## 🗺️ Future Enhancements

- [ ] Export summary tables to CSV
- [ ] Streamlit web dashboard version
- [ ] Predictive trend forecasting using `statsmodels`
- [ ] Extend to additional provinces for cross-provincial comparison
- [ ] Automated CIHI data download on startup

---

## 👤 Author

**Aman**
Healthcare Data Analytics | Winnipeg, Manitoba
Stanford Code in Place · 2026

---

## 📄 License

Open source under the [MIT License](LICENSE).
Mock data is generated for demonstration purposes only.
Real data sourced from CIHI is subject to
[CIHI's terms of use](https://www.cihi.ca/en/about-cihi/privacy-and-security).
