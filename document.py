"""Generate factual notes directly from executed engine output."""
from pathlib import Path
from datetime import datetime, timezone
import json
import hashlib
import pandas as pd
ROOT=Path(__file__).resolve().parent

def main():
    metrics=json.loads((ROOT/'reports/metrics.json').read_text())
    today=datetime.now(timezone.utc).date().isoformat()
    sources={
        'offline_run':True,
        'network_downloads_attempted':False,
        'reason':'User specified no network access; reused cached files from local disk.',
        'downloads':[],
        'cached_sources':[
            dict(file='usd_1y_cached.csv',source_url='https://fred.stlouisfed.org/graph/?id=DGS1',
                 series='DGS1, daily one-year Treasury constant maturity yield, percent',
                 local_origin='../FX_Forward_Exposure_Netting_CVA/data/DGS1.csv'),
            dict(file='eurusd_cached.csv',source_url='https://query2.finance.yahoo.com/v8/finance/chart/EURUSD=X?range=max&interval=1d',
                 series='Yahoo EURUSD=X daily Close, USD per EUR',
                 local_origin='../VaR_Validation_Suite_FHS/data/EURUSD_X.csv')],
        'hypothetical_inputs':['All positions, base zero curves, base FX spots and limits',
                               'Parallel application of observed USD one-year yield change to every USD node',
                               'EUR and JPY rate multipliers and JPY/USD scenario returns'],
        'download_policy':'Optional download_data.py saves raw Treasury CSV and Yahoo JSON; it does not replace the cached calibration inputs automatically.'}
    for s in sources['cached_sources']:
        s.update(download_date=None,cache_copy_date=today,
                 provenance_caveat='Original download date and request URL not preserved in source folder. URL is canonical source, not a verified original request.',
                 sha256=hashlib.sha256((ROOT/'data'/s['file']).read_bytes()).hexdigest())
    existing=ROOT/'data/sources.json'
    if existing.exists():
        sources['downloads']=json.loads(existing.read_text()).get('downloads',[])
    (ROOT/'data/sources.json').write_text(json.dumps(sources,indent=2)+'\n')
    (ROOT/'data/download_status.json').write_text(json.dumps(dict(status='not_attempted_offline',date=today,failures=[]),indent=2)+'\n')
    results=[]
    for r in metrics['scenarios']:
        results.append(f"| {r['scenario']} | {r['full_pnl']:,.2f} | {r['linear_pnl']:,.2f} | {r['explained_pnl']:,.2f} | {r['residual']:,.2f} | {100*r['relative_residual']:.2f}% |")
    notes=f'''# Rates and FX Risk-Factor Sensitivity Ladder and Scenario Engine

## What it is
A USD-reporting valuation and risk engine for a hypothetical USD, EUR and JPY book of fixed coupon bonds, receive-floating/pay-fixed swaps and deliverable FX forwards. It builds a key-rate DV01 ladder, FX delta, currency parallel convexity and a joint rates/FX second-order P&L explain. Full revaluation is the reference for scenario P&L.

## Scope / role
End-to-end local implementation: cached data reuse, explicit hypothetical market parameters, cash-flow valuation, finite differences, event sizing, risk-factor allocation, hypothetical limit flags and independent pricing tests. No network requests were made. The scenario names identify event windows, not fully observed historical curves.

## Tech / skills
Python with numpy and pandas; standard-library unittest, urllib and JSON. No new dependencies installed. Skills demonstrated include multi-currency cash-flow discounting, covered interest parity, key-rate risk, full Hessian attribution, and explainable stress reporting.

## Impact / metrics (all from the runs in this folder)
Run date (UTC): {today}. Exact run command: `python3 engine.py`. Verification command: `python3 -m unittest -v tests`. Documentation command: `python3 document.py`.

- Hypothetical positions: {metrics['position_count']}.
- Base portfolio PV in USD: {metrics['base_pv_usd']:,.2f}.
- Signed net parallel DV01 in USD: {metrics['net_dv01_usd']:,.2f}. Negative means the portfolio gains for an upward parallel rate move under the stated sign convention.
- Breaches against hypothetical limits: {metrics['limit_breaches']}.
- Largest absolute second-order explain residual in USD: {metrics['max_absolute_residual_usd']:,.2f}.

All P&L figures below are USD on today's hypothetical static book, with no passage of time.

| Event-sized scenario | Full revaluation | Linear explain | Linear plus quadratic | Residual | Absolute residual / absolute full P&L |
| --- | ---: | ---: | ---: | ---: | ---: |
{chr(10).join(results)}

## Data provenance
Real cached inputs: Treasury constant maturity one-year yield history (DGS1) and Yahoo EUR/USD daily Close history. Raw cached copies are preserved in `data/usd_1y_cached.csv` and `data/eurusd_cached.csv`. Canonical source URLs, cache copy date, local origin and file hashes are in `data/sources.json`. Original download dates and exact original requests are unknown and recorded as null, rather than invented. These are locally cached CSV exports, not newly downloaded response bytes.

Treasury source: https://fred.stlouisfed.org/graph/?id=DGS1

FX source: https://query2.finance.yahoo.com/v8/finance/chart/EURUSD=X?range=max&interval=1d

Optional Treasury daily par curve downloads and Yahoo FX raw-response downloads are implemented in `download_data.py`. Successful requests record URL and actual download timestamp. Failed requests append `data/download_failures.jsonl`. `data/download_status.json` records that no requests were attempted in this offline build. New downloads are preserved for inspection and are not silently substituted into the calibration.

## Method and assumptions
Base curves are hypothetical continuously compounded zero curves, linearly interpolated in zero rates and flat beyond the end knots. They are not Treasury par yields. Bonds pay semiannual coupons with principal at maturity. Swaps use a single projection and discount curve in each currency, with floating leg PV equal to par minus discounted principal. Forwards receive signed foreign principal and pay signed strike times principal in USD. Foreign PVs are translated using USD per foreign unit. All maturities are measured from a coupon-date valuation without accrued interest.

Each real-data shock uses last available observations on or before the stated window endpoints with a short stale-data tolerance. USD uses the observed one-year yield change as a parallel proxy across its curve. EUR and JPY curves use explicitly hypothetical multiples of that change. EUR/USD uses the observed endpoint percentage move applied to hypothetical base spot. JPY/USD uses a hypothetical percentage move. Actual observation dates, endpoint values, multipliers and returns are saved in `reports/scenario_calibration.csv`. There is no claim that these are observed historical joint rate curves.

Central differences compute gradient and full Hessian. Key-rate DV01 is minus the rate gradient times a basis point, reported in USD. FX delta is USD PV per unit of USD-per-foreign spot, also reported as P&L for a percentage spot move. Currency convexity is the sum of the within-currency Hessian block, with a standardized move P&L. Quadratic explain includes cross-rate and rate/FX effects. Each cross-term is shared equally by its two factors, so factor contributions sum exactly to the sensitivity explain. Unexplained P&L is reported separately, not allocated as though explained.

Limit utilization uses absolute signed net exposures, individual key rates, FX move P&L and nonnegative scenario losses. Limits are hypothetical governance examples. Offsetting positions can reduce net utilization; this is not a gross-exposure control. The EUR and JPY zero rates are shocked without a floor, so a severe scenario can push them negative (the 2008 case takes the JPY one-year rate to about -0.16%), and no check flags this.

## Status
Built and locally verified with deterministic outputs and passing pricing and attribution tests. Reports contain instrument PV, key-rate ladder, FX delta, convexity, the portfolio Hessian, scenario calibration, instrument P&L explain, factor contribution, scenario summary and limit utilization.

## Honest limitations
This is a mixed historical/hypothetical scenario engine, not a fully historical multi-currency market reconstruction. Missing observed curve shapes and JPY history remain explicitly hypothetical. Constant maturity yield changes proxy zero-rate changes. No bootstrapping of par curves, basis curves, credit spreads, collateral, day counts, calendars, resets, cash settlement, transaction costs or default risk. Endpoint windows are chosen examples, not worst-window searches. Large shocks can produce material Taylor residuals, so full revaluation governs stress results. Historical source metadata is incomplete because original retrieval dates were not retained upstream.
'''
    (ROOT/'Project_Notes.md').write_text(notes)
    print('Wrote Project_Notes.md and source metadata from executed metrics.')

if __name__=='__main__': main()
