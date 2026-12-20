"""Hypothetical multi-currency book; cached real USD 1Y and EUR/USD scenario sizing."""
from pathlib import Path
import json
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
TENORS = np.array([1., 2., 5., 10., 30.])
CCYS = ['USD', 'EUR', 'JPY']
FACTORS = [f'{c}_{t:g}Y' for c in CCYS for t in TENORS] + ['EURUSD', 'JPYUSD']
# Hypothetical continuously compounded zero rates and USD per foreign unit.
BASE = np.array([.043,.041,.040,.042,.044, .025,.024,.026,.028,.030,
                 .004,.006,.010,.015,.020, 1.08, 1/150])
STEP = np.array([1e-4]*15 + [1e-4, 1e-6])

def book():
    rows = []
    for c, scale in [('USD',1),('EUR',1),('JPY',150)]:
        rows += [dict(id=c+'_bond', kind='bond', ccy=c, notional=8e6*scale,
                      maturity=7., coupon=.035, fixed=0., strike=0.),
                 dict(id=c+'_swap', kind='swap', ccy=c, notional=12e6*scale,
                      maturity=10., coupon=0., fixed=.032, strike=0.)]
    rows += [dict(id='EUR_forward',kind='forward',ccy='EUR',notional=-5e6,
                  maturity=2.,coupon=0.,fixed=0.,strike=1.09),
             dict(id='JPY_forward',kind='forward',ccy='JPY',notional=9e8,
                  maturity=1.,coupon=0.,fixed=0.,strike=1/148)]
    return rows

def discount(x, ccy, t):
    i = CCYS.index(ccy)*5
    return np.exp(-np.interp(t, TENORS, x[i:i+5])*t)

def spot(x,c):
    return 1. if c=='USD' else x[15 if c=='EUR' else 16]

def value(p, x):
    """USD clean PV, valuation on coupon date; receive float/pay fixed swaps."""
    c, n, T = p['ccy'], p['notional'], p['maturity']
    if p['kind']=='forward':
        return n*(spot(x,c)*discount(x,c,T)-p['strike']*discount(x,'USD',T))
    t = np.arange(.5,T+.01,.5)
    df = discount(x,c,t)
    if p['kind']=='bond':
        local = n*(p['coupon']*.5*df.sum()+df[-1])
    else:
        local = n*(1-df[-1]-p['fixed']*.5*df.sum())
    return local*spot(x,c)

def derivatives(p,x):
    f = value(p,x)
    k = len(x)
    g, h = np.zeros(k), np.zeros((k,k))
    for i in range(k):
        a = np.zeros(k); a[i] = STEP[i]
        g[i] = (value(p,x+a)-value(p,x-a))/(2*STEP[i])
        h[i,i] = (value(p,x+a)-2*f+value(p,x-a))/STEP[i]**2
        for j in range(i):
            b = np.zeros(k); b[j] = STEP[j]
            h[i,j] = h[j,i] = (value(p,x+a+b)-value(p,x+a-b)-value(p,x-a+b)+value(p,x-a-b))/(4*STEP[i]*STEP[j])
    return g,h

def scenarios():
    rates = pd.read_csv(ROOT/'data/usd_1y_cached.csv', index_col=0, parse_dates=True).iloc[:,0]
    fx = pd.read_csv(ROOT/'data/eurusd_cached.csv', index_col=0, parse_dates=True)['Close']
    rates = pd.to_numeric(rates,errors='coerce').dropna()/100
    fx = pd.to_numeric(fx,errors='coerce').dropna()
    def obs(series,date):
        s = series.loc[:date]
        if s.empty or (pd.Timestamp(date)-s.index[-1]).days>7:
            raise ValueError('Missing endpoint: '+date)
        return s.iloc[-1], str(s.index[-1].date())
    specs = [('2008_event','2008-01-02','2008-12-31',.7,.2,.10),
             ('March_2020_event','2020-02-19','2020-03-23',.6,.1,.05),
             ('2022_event','2022-01-03','2022-12-30',.8,.15,-.12)]
    rows, shocks = [], {}
    for name,start,end,eur_scale,jpy_scale,jpy_return in specs:
        r0,d0=obs(rates,start); r1,d1=obs(rates,end)
        f0,e0=obs(fx,start); f1,e1=obs(fx,end)
        dr=r1-r0
        # Real USD 1Y change applied in parallel as a proxy, not an observed curve shock.
        dx=np.r_[np.repeat(dr,5),np.repeat(dr*eur_scale,5),np.repeat(dr*jpy_scale,5),
                 BASE[15]*(f1/f0-1),BASE[16]*jpy_return]
        shocks[name]=dx
        rows.append(dict(scenario=name,usd_start_date=d0,usd_end_date=d1,
                         eur_start_date=e0,eur_end_date=e1,usd_1y_start=r0,usd_1y_end=r1,
                         usd_1y_change_bp=dr*1e4,eurusd_start=f0,eurusd_end=f1,
                         eurusd_return=f1/f0-1,hypothetical_eur_rate_multiplier=eur_scale,
                         hypothetical_jpy_rate_multiplier=jpy_scale,hypothetical_jpyusd_return=jpy_return))
    return pd.DataFrame(rows), shocks

def run():
    out=ROOT/'reports'; out.mkdir(exist_ok=True)
    positions=book(); pd.DataFrame(positions).to_csv(ROOT/'data/hypothetical_book.csv',index=False)
    pd.DataFrame({'factor':FACTORS,'hypothetical_base':BASE,'difference_step':STEP}).to_csv(ROOT/'data/hypothetical_market.csv',index=False)
    calibration,shocks=scenarios(); calibration.to_csv(out/'scenario_calibration.csv',index=False)
    gs,hs,ladder,fxrows,conv=[],[],[],[],[]
    for p in positions:
        g,h=derivatives(p,BASE); gs.append(g); hs.append(h)
        for i in range(15):
            ladder.append(dict(instrument=p['id'],factor=FACTORS[i],dv01_usd=-g[i]*1e-4))
        for i in [15,16]:
            fxrows.append(dict(instrument=p['id'],factor=FACTORS[i],delta_usd_per_unit=g[i],pnl_for_1pct_spot=g[i]*BASE[i]*.01))
        for c in range(3):
            sl=slice(c*5,c*5+5)
            gamma=h[sl,sl].sum()
            conv.append(dict(instrument=p['id'],currency=CCYS[c],parallel_second_derivative=gamma,
                             second_order_pnl_100bp=.5*gamma*.01**2))
    pd.DataFrame(ladder).to_csv(out/'key_rate_dv01.csv',index=False)
    pd.DataFrame(fxrows).to_csv(out/'fx_delta.csv',index=False)
    pd.DataFrame(conv).to_csv(out/'convexity.csv',index=False)
    g=np.sum(gs,axis=0); h=np.sum(hs,axis=0)
    pd.DataFrame(h,index=FACTORS,columns=FACTORS).to_csv(out/'hessian.csv')
    pd.DataFrame([dict(instrument=p['id'],pv_usd=value(p,BASE)) for p in positions]).to_csv(out/'valuation.csv',index=False)
    explain,contrib,summary=[],[],[]
    for name,dx in shocks.items():
        for p,gi,hi in zip(positions,gs,hs):
            full=value(p,BASE+dx)-value(p,BASE)
            linear=gi@dx; quadratic=.5*dx@hi@dx
            explain.append(dict(scenario=name,instrument=p['id'],full_pnl=full,linear_pnl=linear,
                                quadratic_pnl=quadratic,explained_pnl=linear+quadratic,residual=full-linear-quadratic))
        # Split each cross term equally between its two factors for additive allocation.
        allocated=g*dx+.5*dx*(h@dx)
        for i in range(len(dx)):
            contrib.append(dict(scenario=name,factor=FACTORS[i],shock=dx[i],linear_pnl=g[i]*dx[i],
                                quadratic_allocated=.5*dx[i]*(h@dx)[i],total_explained=allocated[i]))
        subset=[r for r in explain if r['scenario']==name]
        row={k:sum(r[k] for r in subset) for k in ['full_pnl','linear_pnl','quadratic_pnl','explained_pnl','residual']}
        row.update(scenario=name,relative_residual=abs(row['residual'])/max(abs(row['full_pnl']),1.))
        summary.append(row)
    limits=[]
    def limit(name,exposure,cap):
        u=abs(exposure)/cap
        limits.append(dict(metric=name,signed_exposure=exposure,hypothetical_limit=cap,utilization=u,
                           flag='BREACH' if u>1 else ('WARNING' if u>=.8 else 'OK')))
    for c in range(3): limit(CCYS[c]+'_net_parallel_DV01',-g[c*5:c*5+5].sum()*1e-4,4500)
    for i in range(15): limit(FACTORS[i]+'_key_DV01',-g[i]*1e-4,2500)
    for i in [15,16]: limit(FACTORS[i]+'_1pct_PNL',g[i]*BASE[i]*.01,60000)
    for r in summary: limit(r['scenario']+'_stress_loss',max(-r['full_pnl'],0),750000)
    pd.DataFrame(explain).to_csv(out/'instrument_pnl_explain.csv',index=False)
    pd.DataFrame(contrib).to_csv(out/'factor_contributions.csv',index=False)
    pd.DataFrame(summary).to_csv(out/'scenario_summary.csv',index=False)
    pd.DataFrame(limits).to_csv(out/'limit_utilization.csv',index=False)
    metrics=dict(position_count=len(positions),base_pv_usd=sum(value(p,BASE) for p in positions),
                 net_dv01_usd=-g[:15].sum()*1e-4,limit_breaches=sum(r['flag']=='BREACH' for r in limits),
                 max_absolute_residual_usd=max(abs(r['residual']) for r in summary),scenarios=summary)
    (out/'metrics.json').write_text(json.dumps(metrics,indent=2)+'\n')
    print(json.dumps(metrics,indent=2))
    return metrics

if __name__=='__main__': run()
