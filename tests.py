"""Independent pricing identities and explain invariants, using standard unittest."""
import unittest
import numpy as np
import pandas as pd
import engine as e

class EngineTests(unittest.TestCase):
    def test_zero_coupon_bond(self):
        p=dict(e.book()[0],coupon=0.,maturity=5.)
        self.assertAlmostEqual(e.value(p,e.BASE),p['notional']*np.exp(-.04*5),places=7)

    def test_par_swap_and_receiver_sign(self):
        p=e.book()[1].copy()
        t=np.arange(.5,10.01,.5); df=e.discount(e.BASE,'USD',t)
        p['fixed']=(1-df[-1])/(.5*sum(df))
        self.assertAlmostEqual(e.value(p,e.BASE),0.,places=7)
        x=e.BASE.copy(); x[:5]+=.001
        self.assertGreater(e.value(p,x),0)

    def test_forward_cip_and_fx_delta(self):
        p=e.book()[-2].copy(); T=p['maturity']
        p['strike']=e.BASE[15]*e.discount(e.BASE,'EUR',T)/e.discount(e.BASE,'USD',T)
        self.assertAlmostEqual(e.value(p,e.BASE),0.,places=7)
        g,_=e.derivatives(p,e.BASE)
        self.assertAlmostEqual(g[15],p['notional']*e.discount(e.BASE,'EUR',T),places=4)

    def test_dv01_parallel_and_convexity(self):
        p=e.book()[0]; g,h=e.derivatives(p,e.BASE)
        dx=np.zeros(17); dx[:5]=1e-4
        down=e.value(p,e.BASE-dx); up=e.value(p,e.BASE+dx)
        self.assertAlmostEqual(-g[:5].sum()*1e-4,(down-up)/2,delta=.01)
        self.assertGreater(h[:5,:5].sum(),0)

    def test_taylor_improvement_and_allocation(self):
        g=np.zeros(17); h=np.zeros((17,17)); full=0
        dx=np.r_[np.repeat(.001,15),.001,.00001]
        for p in e.book():
            gi,hi=e.derivatives(p,e.BASE); g+=gi; h+=hi
            full+=e.value(p,e.BASE+dx)-e.value(p,e.BASE)
        linear=g@dx; second=.5*dx@h@dx
        self.assertLess(abs(full-linear-second),abs(full-linear))
        self.assertAlmostEqual(sum(g*dx+.5*dx*(h@dx)),linear+second,places=7)
        np.testing.assert_allclose(h,h.T)

    def test_saved_report_reconciliation(self):
        out=e.ROOT/'reports'
        summary=pd.read_csv(out/'scenario_summary.csv').set_index('scenario')
        explain=pd.read_csv(out/'instrument_pnl_explain.csv').groupby('scenario').sum(numeric_only=True)
        contributions=pd.read_csv(out/'factor_contributions.csv').groupby('scenario').sum(numeric_only=True)
        for name in summary.index:
            self.assertAlmostEqual(summary.loc[name,'full_pnl'],explain.loc[name,'full_pnl'],places=6)
            self.assertAlmostEqual(summary.loc[name,'explained_pnl'],contributions.loc[name,'total_explained'],places=6)
            self.assertAlmostEqual(summary.loc[name,'full_pnl'],summary.loc[name,'explained_pnl']+summary.loc[name,'residual'],places=6)
        limits=pd.read_csv(out/'limit_utilization.csv')
        np.testing.assert_allclose(limits.utilization,abs(limits.signed_exposure)/limits.hypothetical_limit)
        self.assertTrue((limits.loc[limits.utilization>1,'flag']=='BREACH').all())

    def test_historical_endpoints(self):
        calibration,shocks=e.scenarios()
        self.assertEqual(len(calibration),3)
        self.assertGreater(calibration.loc[calibration.scenario=='2022_event','usd_1y_change_bp'].iloc[0],0)
        self.assertTrue(all(len(x)==17 for x in shocks.values()))
        self.assertTrue(all(np.all(e.BASE[15:]+x[15:]>0) for x in shocks.values()))

if __name__=='__main__': unittest.main()
