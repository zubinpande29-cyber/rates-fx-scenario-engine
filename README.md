# Rates and FX sensitivity and scenario engine

A hypothetical USD, EUR and JPY book of bonds, swaps and FX forwards with key-rate DV01, FX delta, convexity, full revaluation and second-order P&L attribution.

Run from this directory with Python and the existing numpy and pandas packages:

```sh
python3 engine.py
python3 -m unittest -v tests
python3 document.py
```

The engine prints headline metrics and writes CSV reports plus `reports/metrics.json`. `Project_Notes.md` describes results, assumptions and limitations. Tests cover analytical pricing identities, swap direction, covered interest parity, delta, convexity, Taylor improvement and additive factor allocation.

Real cached USD one-year Treasury yields and EUR/USD prices size the event windows in `reports/scenario_calibration.csv`. All positions, base market curves and spots, limits, non-USD rate mappings and JPY shocks are hypothetical. The USD one-year change is applied as a parallel proxy. These are mixed historical/hypothetical stresses, not fully observed historical multi-currency shocks. Full revaluation is authoritative; sensitivity residuals remain visible.

Inputs are self-contained in `data/`. `data/sources.json` records canonical URLs, copy dates, SHA-256 hashes and missing original retrieval dates. No network access is required or attempted by the reproduce commands. The optional `python3 download_data.py` uses Treasury CSV and Yahoo chart endpoints, records download timestamps, preserves raw responses and logs failures. It requires network access and does not automatically change the offline calibration inputs.

Inspect `reports/key_rate_dv01.csv`, `fx_delta.csv`, `convexity.csv`, `factor_contributions.csv`, `instrument_pnl_explain.csv` and `limit_utilization.csv` for detailed risk and scenario drivers. DV01 uses the value gain for a downward basis-point move. FX quotes are USD per foreign unit. Signed notionals represent long or short exposures. Warning and breach flags use hypothetical limits and absolute net exposures.
