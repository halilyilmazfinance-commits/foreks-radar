from unittest import TestCase
from decimal import Decimal
import strategy,market

class DollarPlans(TestCase):
    rates=dict(USDTRY=43.12,USDJPY=150.13,GBPUSD=1.26,EURUSD=1.07932,USDCHF=.89,USDCAD=1.41,USDZAR=18.3)

    def test_universe(self):
        for s in strategy.SYMBOLS:
            for side in (1,-1):
                with self.subTest(symbol=s,direction=side):
                    p=self.rates.get(s,1000)
                    u,d,f=market.contract(s,p,self.rates)
                    plan=strategy.fixed_plan(p,side,d,u,f)
                    self.assertIsNotNone(plan)
                    self.assertTrue(strategy.verify_plan(dict(plan,unit=u,fx=f,sign=side)))
                    entry,tp,sl=[Decimal(str(plan[k])) for k in ('entry','tp','sl')]
                    self.assertEqual(tp-entry,entry-sl)
                    delta=float(tp-entry)*side
                    self.assertGreater(delta,0)
                    self.assertAlmostEqual(delta*u*f,plan['gain'],places=6)
                    self.assertAlmostEqual(float(sl-entry)*side*u*f,plan['loss'],places=6)
                    self.assertLessEqual(plan['gain'],500)
                    self.assertGreater(plan['gain']+u*f*10**(-d),500-1e-7)

    def test_exact_amounts(self):
        for s,p,delta in [('EURUSD',1.07,.005),('XAUUSD',3608,5),('XAGUSD',42,.1),
                          ('WTI',80,.5),('NASDAQ',20500,25),('AAPL',200,5),('THYAO',300,215.6)]:
            u,d,f=market.contract(s,p,self.rates)
            r=strategy.fixed_plan(p,1,d,u,f)
            self.assertEqual((r['gain'],r['loss']),(500,-500))
            self.assertAlmostEqual(r['tp']-p,delta)
            self.assertAlmostEqual(p-r['sl'],delta)
    def test_old_asymmetric_sample(self):
        r=strategy.fixed_plan(3608,1,2,100,1)
        self.assertEqual((r['tp'],r['sl']),(3613,3603))
        self.assertFalse(strategy.verify_plan(dict(r,unit=100,fx=1,sign=1,sl=3605)))
    def test_atr_cannot_override_amount(self):
        for atr in (.01,100):
            r=strategy.levels(3608,0,dict(atr=atr,sign=1,level=3607.999),2,100,1)
            self.assertEqual((r['gain'],r['loss']),(500,-500))
    def test_unavailable(self):
        self.assertIsNone(strategy.fixed_plan(1,1,2,100,1))
        self.assertIsNone(strategy.fixed_plan(1,1,2,100,float('nan')))
        with self.assertRaises(KeyError):market.contract('DAX',20000,{})
        self.assertEqual(market.conversion_symbol('EURJPY'),'USDJPY')
        self.assertEqual(market.conversion_symbol('ASELS'),'USDTRY')
