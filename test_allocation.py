import unittest
from datetime import datetime
from strategy import TR,allowed,fixed_plan
import allocation as a, market,sessions

class Quotas(unittest.TestCase):
    now=datetime(2026,12,29,8,tzinfo=TR).timestamp()
    lists=dict(BIST100=a.TR_STOCK,Nasdaq30=a.US,Crypto25=['BTC-USD','ETH-USD','SOL-USD','XRP-USD'])
    def test_full_day(self):
        seq=('XAUUSD XAGUSD WTI EURUSD NASDAQ DAX AAPL THYAO XAUUSD GBPJPY '
             'BTC-USD ASELS XAGUSD MSFT GBPUSD BRENT XAUUSD TUPRS BIMAS COPPER ETH-USD SOL-USD XRP-USD').split()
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

class WeekendCrypto(unittest.TestCase):
    sat=datetime(2027,1,2,tzinfo=TR).timestamp()
    coins=[f'C{i}-USD' for i in range(1,51)]
    lists=dict(Crypto25=coins,BIST100=[],Nasdaq30=[])

    def test_budget(self):
        for delta,limit in [(-1,4),(0,10),(172799,10),(172800,4)]:
            now=self.sat+delta
            self.assertEqual(sum(a.limits(now).values()),10 if limit==10 else 23)
            for n in (limit-1,limit):
                records=[dict(symbol=s,start=now) for s in self.coins[:n]]
                self.assertEqual(a.available(records,self.coins[-1],now,self.lists),n<limit)
        self.assertFalse(a.available([], 'C51-USD',self.sat,self.lists))
        self.assertFalse(a.available([], 'USDT-USD',self.sat,dict(Crypto25=['USDT-USD'])))

    def test_total_and_score(self):
        from strategy import daily_limit
        for delta,cap,floor in [(0,10,80),(86400,10,80),(172800,23,70)]:
            now=self.sat+delta+50000
            self.assertEqual(a.score_floor('BTC-USD',now,70),floor)
            self.assertEqual(daily_limit(now),cap)
            rows=[dict(symbol=s,start=now-(i+1)*1300,term='Kısa') for i,s in enumerate(self.coins[:cap])]
            self.assertTrue(allowed(rows[:-1],self.coins[-1],'Kısa',now))
            self.assertFalse(allowed(rows,self.coins[-1],'Kısa',now))
        self.assertEqual(a.score_floor('XAUUSD',self.sat,70),70)

    def test_rotation(self):
        for wide,weekend,n in [(True,True,50),(False,True,15),(False,False,5)]:
            seen=set()
            for cycle in range(7):
                seq=[s for s in a.rotate(a.CORE,self.lists,cycle,wide,weekend) if s.endswith('-USD')]
                self.assertTrue(set(self.coins[:n])<=set(seq))
                seen.update(seq)
            self.assertEqual(seen,set(self.coins))

    def test_finalists(self):
        import evaluation
        rows=[((i,),dict(symbol=self.coins[i-1]),[]) for i in range(1,51)]
        rows.append(((49.5,),dict(symbol='XAUUSD'),[]))
        finalists=list(evaluation.finalists(rows,self.lists))
        self.assertEqual(len(finalists),20)
        expected=[5,'x',4,3,2,1,*range(15,5,-1),50,49,48,47]
        self.assertEqual([r[1]['symbol'] for r in finalists],
                         ['XAUUSD' if n=='x' else self.coins[n-1] for n in expected])
        self.assertEqual(a.prioritize([rows[49],rows[14],rows[4]],self.lists),
                         [rows[4],rows[14],rows[49]])

    def test_sources_and_cache_upgrade(self):
        from unittest.mock import patch
        import json
        rows=[dict(symbol='C'+str(i),rank=str(i),market_cap_rank=i) for i in range(1,51)]
        with patch.object(a,'get',side_effect=[b'[]',json.dumps(dict(data=rows))]):
            self.assertEqual(a.coins(),self.coins)
        db={'rankings':{'Crypto25':dict(time=self.sat,items=self.coins[:25])}}
        with patch.object(a,'get',return_value=json.dumps(rows)),patch.object(a,'bist',return_value=['B'+str(i) for i in range(100)]),patch.object(a,'nasdaq',return_value=['A'+str(i) for i in range(30)]),patch.object(a,'US',[]),patch.object(a,'TR_STOCK',[]),patch.object(a.news,'KEYS',{}):
            self.assertEqual(a.refresh(db,self.sat)['Crypto25'],self.coins)

    def test_new_reference(self):
        for p in (0.000012,0.023,1.23,31,235,6500):
            unit,digits,fx=market.contract('C50-USD',p,{})
            for sign in [1,-1]:
                plan=fixed_plan(p,sign,digits,unit,fx)
                self.assertEqual((plan['gain'],plan['loss']),(500,-500))
