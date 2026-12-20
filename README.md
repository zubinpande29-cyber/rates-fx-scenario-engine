# Rates and FX sensitivity and scenario engine

Computes key-rate DV01, FX delta and convexity for a hypothetical USD, EUR and JPY book of bonds, swaps and FX forwards, then compares full revaluation with second-order P&L attribution across three stress events.

**Data:** HYPOTHETICAL: all positions, base curves and spots, limits, non-USD rate mappings and JPY shocks. REAL (cached public): USD one-year Treasury yields and EUR/USD prices, used only to size the three event windows in `reports/scenario_calibration.csv`. The scenarios are therefore mixed historical/hypothetical stresses, not observed multi-currency shocks.

## Results

From `reports/metrics.json`, `scenario_summary.csv` and `limit_utilization.csv`:

| Metric | Value |
|---|---|
| Base PV (8 positions) | $24,661,672 |
| Net parallel DV01 | -$16,836 |
| Full revaluation P&L, 2008 event | -$2,058,468 |
| Full revaluation P&L, March 2020 event | -$597,691 |
| Full revaluation P&L, 2022 event | +$1,753,151 |
| Largest attribution residual | $155,228 (8.9% of P&L, 2022 event) |
| Hypothetical limit breaches | 9 |

![Scenario P&L by event and key-rate DV01 ladder](reports/scenario_chart.png)

## How to run

Needs Python 3 with numpy, pandas and matplotlib. No network access.

```sh
python3 engine.py
python3 -m pytest -q tests.py             # or: python3 -m unittest -v tests
python3 document.py                       # regenerates Project_Notes.md from the metrics
python3 make_chart.py                     # rebuilds reports/scenario_chart.png
```

## Limits

- Everything about the book and its limits is hypothetical; limit breaches are against made-up limits.
- The USD one-year yield change is applied as a parallel proxy, and EUR and JPY rate moves and the JPY spot shock are hypothetical multipliers.
- Full revaluation is authoritative. The linear plus convexity attribution leaves a visible residual, largest in the 2022 event ($155,228, 8.9%).
- DV01 uses the value gain for a downward one bp move. FX quotes are USD per foreign unit. Flags use absolute net exposures.

## Details

A hypothetical USD, EUR and JPY book of bonds, swaps and FX forwards with key-rate DV01, FX delta, convexity, full revaluation and second-order P&L attribution.

The engine prints headline metrics and writes CSV reports plus `reports/metrics.json`. `Project_Notes.md` describes results, assumptions and limitations. Tests cover analytical pricing identities, swap direction, covered interest parity, delta, convexity, Taylor improvement and additive factor allocation.

Real cached USD one-year Treasury yields and EUR/USD prices size the event windows in `reports/scenario_calibration.csv`. All positions, base market curves and spots, limits, non-USD rate mappings and JPY shocks are hypothetical. The USD one-year change is applied as a parallel proxy. These are mixed historical/hypothetical stresses, not fully observed historical multi-currency shocks. Full revaluation is authoritative; sensitivity residuals remain visible.

Inputs are self-contained in `data/`. `data/sources.json` records canonical URLs, copy dates, SHA-256 hashes and missing original retrieval dates. No network access is required or attempted by the reproduce commands. The optional `python3 download_data.py` uses Treasury CSV and Yahoo chart endpoints, records download timestamps, preserves raw responses and logs failures. It requires network access and does not automatically change the offline calibration inputs.

Inspect `reports/key_rate_dv01.csv`, `fx_delta.csv`, `convexity.csv`, `factor_contributions.csv`, `instrument_pnl_explain.csv` and `limit_utilization.csv` for detailed risk and scenario drivers. DV01 uses the value gain for a downward basis-point move. FX quotes are USD per foreign unit. Signed notionals represent long or short exposures. Warning and breach flags use hypothetical limits and absolute net exposures.
