import unittest
from datetime import datetime
from strategy import TR,allowed,fixed_plan
import allocation as a, market,sessions

class Quotas(unittest.TestCase):
    now=datetime(2026,12,29,8,tzinfo=TR).timestamp()
    lists=dict(BIST100=a.TR_STOCK,Nasdaq30=a.US,Crypto25=['BTC-USD','ETH-USD'])
    def test_full_day(self):
        seq=('XAUUSD XAGUSD WTI EURUSD NASDAQ DAX AAPL THYAO XAUUSD GBPJPY '
             'BTC-USD ASELS XAGUSD MSFT GBPUSD BRENT XAUUSD TUPRS BIMAS COPPER').split()
        records=[]
        for i,s in enumerate(seq):
            t=self.now+i*1800
            self.assertTrue(allowed(records,s,'Kısa',t))
            self.assertTrue(a.available(records,s,t,self.lists))
            records.append(dict(symbol=s,term='Kısa',start=t,result='TP'))
        self.assertEqual(a.counts(records,t),a.LIMITS)
        for s in seq+['ETH-USD','GARAN','AMD','USDJPY','SP500']:
            self.assertFalse(a.available(records,s,t,self.lists))
    def test_midnight(self):
        t=self.now+16*3600
        rows=[dict(start=t-60,symbol='DAX')]
        self.assertFalse(a.available(rows,'DAX',t-1,self.lists))
        self.assertTrue(a.available(rows,'DAX',t,self.lists))
    def test_no_leak(self):
        for s in ['BTC-USD','AAPL','THYAO','unknown']:
            self.assertFalse(a.available([],s,self.now,{}))
        self.assertFalse(a.available([dict(symbol='GBPUSD',start=self.now)],'GBPUSD',self.now,self.lists))
        self.assertTrue(a.available([dict(symbol='GBPUSD',start=self.now)],'GBPJPY',self.now,self.lists))
    def test_all_rotations(self):
        lists={k:[k+str(i) for i in range(n)] for k,n in a.SIZES.items()}
        lists['Crypto25']=[f'C{i}-USD' for i in range(25)]
        seen=set()
        for n in range(7):
            row=a.rotate(a.CORE,lists,n)
            self.assertEqual(len(row),len(set(row)))
            seen.update(row)
        for group in lists.values():self.assertTrue(set(group)<=seen)
    def test_crypto(self):
        for s,p in [('BTC-USD',48000),('ETH-USD',1500),('XRP-USD',.75)]:
            self.assertEqual(market.source(s),s)
            self.assertIsNone(market.conversion_symbol(s))
            self.assertTrue(sessions.ready(s,(self.now,p,[]),self.now))
            u,d,f=market.contract(s,p,{})
            for sign in (1,-1):
                plan=fixed_plan(p,sign,d,u,f)
                self.assertEqual((plan['gain'],plan['loss']),(500,-500))
