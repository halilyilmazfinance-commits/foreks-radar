import unittest, random, json
from unittest.mock import patch
from collections import Counter
import strategy,allocation,quality,oversight,radar,panel6,v5,evaluation as ev,factors
from test_radar import sample

class Review(unittest.TestCase):
    def test_unique_and_scenarios(self):
        plans={i:dict(symbol=str(i%19),score=i,status='puanlandı') for i in range(76)}
        plans[76]=dict(symbol='extra',score=100,status='koşullu')
        self.assertEqual(len(ev.distinct(plans)),19)
        self.assertEqual(ev.distinct(plans)[0]['score'],75)
        self.assertFalse(radar.selection.ready(ev.distinct(plans)))
        plans[76]['status']='puanlandı'
        self.assertTrue(radar.selection.ready(ev.distinct(plans)))
        self.assertEqual(len(list(ev.finalists([(v['score'],v,None) for v in plans.values()]))),20)

    def test_volatility(self):
        days=[[i*86400,100,102,99,101,5] for i in range(121)]
        days.append([121*86400,100,9999,99,101,5])
        self.assertEqual(ev.ranges(days,121*86400),{'20':3,'60':3,'120':3})
        self.assertEqual(ev.ranges(days,200*86400),{})

    def test_traps_and_future(self):
        r,b=sample()
        r.update(v5.features(b),cost_r=.1,aligned=15)
        history=[dict(r,closed=r['start']+1,net_r=1)]*50
        x=ev.evaluate(r,b,{'20':.5},history)
        self.assertEqual(sum(ev.WEIGHTS.values()),100)
        self.assertEqual(x['similar'],0)
        self.assertIn('güçlü_bariyer',x['blocked'])
        self.assertIn('vade_mesafesi',x['blocked'])
        self.assertLessEqual(x['score'],100)
        r.update(vol=.1,cost_r=.3)
        self.assertIn('zayıf_hacim',ev.evaluate(r,b,{},[])['blocked'])

    def test_equity_diversification(self):
        def q(seed):
            rng=random.Random(seed)
            return 100*900,1,[[i*900,1,2,1,1+rng.random(),10] for i in range(100)]
        a=[dict(symbol='AAPL',sign=1)]
        self.assertFalse(quality.portfolio(a,'MSFT',1,90000,{'AAPL':q(1),'MSFT':q(1)}))
        self.assertTrue(quality.portfolio(a,'MSFT',1,90000,{'AAPL':q(1),'MSFT':q(2)}))
        self.assertFalse(quality.portfolio(a,'MSFT',1,90000,{'MSFT':q(2)}))

    def test_tick(self):
        q=(1000,20000,[])
        data=dict(symbol='USTEC',timestamp='1970-01-01T00:16:40Z',bid=19999,ask=20001,stale=False,marketState='open')
        with patch('market.read',return_value=data),patch('time.time',return_value=1000):
            obs=factors.index_cost('NASDAQ',q)
            self.assertAlmostEqual(obs[-1],2.02)
            self.assertIsNone(factors.index_cost('DAX',q))
            self.assertIsNone(factors.index_cost('NASDAQ',(1000,21000,[])))
            self.assertEqual(factors.friction({'index_quotes':{'NASDAQ':obs}},'NASDAQ',(1000,20001,[]),7),7)

    def test_panel(self):
        now=1798563600
        rows=[dict(message=1,start=now-4000,closed=now-1200,net_r=-1.1,cost_r=.1,loss=-500,result='SL',symbol='DAX',tf='H1'),
              dict(message='pending',start=now-600,symbol='WTI',tf='M15')]
        date=str(strategy.day(now))
        db=dict(heartbeat=now,records=rows,health=dict(pending=1,lag_seconds=760,fresh=20,news=3,selection={}),daily_reports={date:{}})
        t=oversight.summarize(db,now,{'DAX':Counter({'<x>':1})})
        self.assertEqual(t['published'],1)
        self.assertEqual(t['manager']['net_usd'],-550)
        self.assertEqual(t['manager']['gross_usd'],-500)
        self.assertEqual(t['manager']['loss_run'],1)
        self.assertEqual(t['live_days'],1)
        self.assertIn('Tarama gecikti',panel6.report(db))
        self.assertNotIn('<x>',panel6.report(db))
        json.dumps(db,allow_nan=False)

    def test_schedule(self):
        self.assertFalse(radar.scan_due({'scan_start':1000},1144))
        self.assertTrue(radar.scan_due({'scan_start':1000},1150))
        lists={k:[str(i)+k for i in range(n)] for k,n in allocation.SIZES.items()}
        lists['Crypto25']=[f'X{i}-USD' for i in range(25)]
        items=allocation.rotate(strategy.CORE,lists,2,True)
        self.assertTrue(all(set(x)<=set(items) for x in lists.values()))
    def test_no_open_repeat(self):
        row=dict(start=10000,symbol='XAUUSD',term='Kısa',closed=11000)
        self.assertFalse(strategy.allowed([row],'XAUUSD','Kısa',14500))
        self.assertTrue(strategy.allowed([dict(row,result='TP')],'XAUUSD','Kısa',14500))
        self.assertFalse(strategy.allowed([dict(row,result='SL')],'XAUUSD','Kısa',14500))
    def test_simulation_never_posts(self):
        with patch.object(radar,'telegram') as send:
            radar.send({'shadow':True,'lab':'Alternatif puan'},'demo',b'image')
            send.assert_not_called()

    def test_independent_shadow_quota(self):
        a=dict(shadow=True,lab='Alternatif puan',validation=1)
        self.assertEqual(ev.challenger_rows([a,dict(a,lab='EMA devam'),dict(a,paired=True),
                           dict(a,shadow=False),dict(a,validation=0)]),[a])

    def test_validation_no_double_count_or_leak(self):
        t=1798541000
        a=dict(symbol='DAX',tf='H1',bar=1,start=t-100,closed=t,net_r=1,
               shadow=True,lab='Alternatif puan',validation=1,result='TP')
        db=dict(shadow=[a,a,dict(a,bar=2,closed=t+1),dict(a,bar=3,result='Belirsiz'),
            dict(a,bar=4,paired=True),dict(a,bar=5,lab='EMA devam')])
        v=oversight.validation(db,t)
        self.assertEqual(v['priced'],1)
        self.assertIsNone(v['factor'])
        self.assertFalse(v['review'])

    def test_acceptance_requires_holdout(self):
        t=1798541000
        a=dict(symbol='DAX',tf='H1',start=t-100,closed=t,shadow=True,lab='Alternatif puan',validation=1)
        data=[dict(a,bar=i,net_r=1 if i%3 else -1,result='TP' if i%3 else 'SL') for i in range(500)]
        good=dict(challenger=dict(priced=200,mean_r=.1,profit_factor=1.4))
        db=dict(shadow=data,year_review=dict(start=t-365*86400,end=t,year=good),
                daily_reports={str(strategy.day(t-i*86400)):dict(validation_scan=True) for i in range(30)})
        self.assertFalse(oversight.validation(db,t)['review'])
        db['year_review']['holdout']=good
        self.assertTrue(oversight.validation(db,t)['review'])
        data.pop()
        self.assertFalse(oversight.validation(db,t)['review'])
