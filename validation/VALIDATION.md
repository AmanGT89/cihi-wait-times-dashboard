# Data Validation — WITHDRAWN (December 2026)

> **This validation is withdrawn. It did not show what it claimed.**
>
> The table below compared the dashboard's output with a column labelled
> "Real CIHI", but the dashboard's data file was the mock dataset produced by
> `_generate_mock_excel()` (confirmed identical, cell for cell). The real CIHI
> table, *Wait Times for Priority Procedures, by Province and Canada, 2008 to
> 2024*, has no 2024-2025 period, so the "Real CIHI" values could not have come
> from it. The check was circular and proves nothing about real wait times.
>
> For comparison, the real April–September 2024 medians are: Hip Replacement
> Canada 125 days, Manitoba 175 days; Knee Replacement Canada 151 days,
> Manitoba 243 days; CT Scan Canada 16 days; MRI Scan Manitoba 104 days.
>
> See the correction notice at the top of `README.md` for what happened and
> what changes with real data. The original text is kept below for the record.

---

# Data Validation

The mock-generated data was independently validated against the real
CIHI Wait Times for Priority Procedures dataset using Microsoft Excel.

## Method
- Downloaded real CIHI XLSX from cihi.ca
- Cross-referenced 2024-2025 values for all 6 procedures across
  Canada, Manitoba, and WRHA using pivot tables and manual lookup
- Compared against dashboard mock data output (Menu Option 1)

## Results — 6 of 6 values matched exactly

| Procedure | Region | Dashboard | Real CIHI | Match |
|---|---|---|---|---|
| Hip Replacement | Canada | 116 days | 116 days | ✅ |
| Hip Replacement | Manitoba | 144 days | 144 days | ✅ |
| Knee Replacement | Canada | 139 days | 139 days | ✅ |
| Knee Replacement | Manitoba | 168 days | 168 days | ✅ |
| CT Scan | Canada | 19 days | 19 days | ✅ |
| MRI Scan | Manitoba | 59 days | 59 days | ✅ |

## Conclusion
Dashboard output is consistent with published CIHI data.
Mock data generator produces accurate baseline values.

## Source
CIHI Wait Times for Priority Procedures in Canada
https://www.cihi.ca/en/wait-times-for-priority-procedures-in-canada-series
