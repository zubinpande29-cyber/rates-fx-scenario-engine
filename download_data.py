"""Optional public-data downloader. Not needed for the cached offline run."""
from pathlib import Path
from datetime import datetime, timezone
import json
import urllib.request

ROOT=Path(__file__).resolve().parent/'data'

def main():
    manifest=json.loads((ROOT/'sources.json').read_text())
    requests=[(f'treasury_{y}.csv',f'https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/{y}/all?type=daily_treasury_yield_curve&field_tdr_date_value={y}&page&_format=csv') for y in [2008,2020,2022]]
    requests += [('eurusd_yahoo.json','https://query2.finance.yahoo.com/v8/finance/chart/EURUSD=X?range=max&interval=1d'),('usdjpy_yahoo.json','https://query2.finance.yahoo.com/v8/finance/chart/JPY=X?range=max&interval=1d')]
    for filename,url in requests:
        stamp=datetime.now(timezone.utc).isoformat()
        try:
            req=urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0'})
            with urllib.request.urlopen(req,timeout=30) as response: raw=response.read()
            if filename.endswith('.json'):
                obj=json.loads(raw)
                if not obj.get('chart',{}).get('result'): raise ValueError('No chart data')
            elif b'Date' not in raw[:2000]: raise ValueError('Not Treasury CSV')
            (ROOT/filename).write_bytes(raw)
            manifest['downloads'].append(dict(file=filename,url=url,download_date=stamp))
        except Exception as exc:
            with (ROOT/'download_failures.jsonl').open('a') as f:
                f.write(json.dumps(dict(url=url,attempt_date=stamp,error=str(exc)))+'\n')
    (ROOT/'sources.json').write_text(json.dumps(manifest,indent=2)+'\n')

if __name__=='__main__': main()
