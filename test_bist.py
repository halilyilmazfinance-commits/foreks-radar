import unittest
from datetime import datetime
from unittest.mock import patch
from concurrent.futures import Future
import bist_feed as b,radar,market,publish
from strategy import TR

class Bist(unittest.TestCase):
    def setUp(self):
        self.t=datetime(2026,12,31,12,0,tzinfo=TR).timestamp()
        self.r=dict(symbol='THYAO',entry=100,sl=98,tp=102,sign=1,term='Kısa',version=6,
                    delayed=True,quote=self.t-900,start=self.t+2,cursor=self.t+2,end=self.t+3600,
                    message=9,digits=2,atr=1,unit=100,score=80,ref='Yahoo',cost_r=.1)
    def test_clock(self):
        for age,ok in [(899,False),(900,True),(1200,True),(1201,False)]:
            q=b.Delayed((self.t-age,100,[]))
            self.assertEqual(b.ready('THYAO',q,self.t),ok)
            self.assertFalse(b.ready('EURUSD',q,self.t))
            self.assertFalse(b.ready('THYAO',tuple(q),self.t))
        self.assertFalse(b.ready('THYAO',b.Delayed((self.t-8100,100,[])),self.t-7200))
    def test_prices(self):
        for other,status in [(99,'fiyat_uyuşmazlığı'),(100,'gecikmeli_fiyat')]:
            job=Future()
            job.set_result({'THYAO':(self.t-900,other,'Döviz.com')})
            report={}
            token=b.scan.set((job,report))
            try:
                with patch('time.time',return_value=self.t),patch.object(market,'_chart',return_value=(self.t-900,100,[[self.t-900,0],[self.t-1800,0]])):
                    q=b.observe('THYAO',{'providers':{}})
                    self.assertEqual(report['THYAO']['status'],status)
                    if other==99:self.assertIsNone(q)
                    else:self.assertEqual(q[2],[[self.t-1800,0]])
            finally:b.scan.reset(token)
    def test_backups(self):
        h='<tr data-name="THYAO - THY"><td class="text-bold">1.012,50</td><td class="col-price time pl-16">11:45</td></tr>'
        stamp=datetime.fromtimestamp(self.t,TR)
        self.assertEqual(b.table(h,stamp)['THYAO'][:2],(self.t-900,1012.5))
        with patch.object(b,'page',return_value=('<title>THYAO Hisse</title><dd class="m26-mchart__value">₺1.012,50</dd>Son güncelleme 11:45 GMT+3',stamp)):
            self.assertEqual(b.midas('THYAO')[:2],(self.t-900,1012.5))
    def test_outcomes(self):
        for hi,lo,expected in [(103,100,'TP'),(101,97,'SL'),(103,97,'Belirsiz')]:
            r=self.r.copy()
            bars=[[self.t,100,105,96,101,0],[self.t+60,101,104,101,102,0],
                  [self.t+120,100,101,99,100,0],[self.t+180,100,hi,lo,100,0]]
            with patch.object(radar,'send') as send:
                radar.follow(r,self.t+1100,{},dict(THYAO=bars))
                self.assertNotIn('result',r)
                radar.follow(r,self.t+1200,{},dict(THYAO=bars))
                radar.follow(r,self.t+1200,{},dict(THYAO=bars))
                self.assertEqual(r['result'],expected)
                self.assertEqual(send.call_count,int(expected=='TP'))
    def test_unfilled(self):
        self.assertEqual(b.activate(self.r,[[self.t+60,103,104,102,103,0]],self.r['end']),'Giriş gerçekleşmedi')
    def test_ambiguous(self):
        self.assertEqual(b.activate(self.r,[[self.t+60,100,103,99,100,0]],self.t+120),'Belirsiz')
    def test_caption(self):
        msg=publish.caption(self.r)
        self.assertIn('15 dk gecikmeli',msg)
        self.assertNotIn('teyit',publish.tp_message(self.r))
        self.assertIn('TP oldu',publish.tp_message(self.r))
        for lots in (None,100):
            msg=publish.caption(dict(self.r,bist_sized=True,unit=863873,gain=500,cfd_lots=lots,contract_size=1))
            for word in ('863873','adet','lot','Brüt','USD','teyit','takibi','örnek','SimpleFX'):
                self.assertNotIn(word,msg)
    def test_position(self):
        import strategy
        for s in ('THYAO','AKBNK'):
            for d in (-1,1):
                for p in (50,100,249.90,340,500,1000,2500):
                    x=b.size(s,p,d,1.5,1/51.8)
                    self.assertIsNotNone(x)
                    self.assertLessEqual(x['gain'],500)
                    self.assertAlmostEqual(d*(x['tp']-p)*x['unit']/51.8,x['gain'],6)
                    self.assertAlmostEqual(d*(x['sl']-p)*x['unit']/51.8,x['loss'],6)
                    r=dict(x,sign=d,symbol=s,atr=1.5,fx=1/51.8)
                    self.assertTrue(strategy.verify_plan(r))
                    self.assertFalse(strategy.verify_plan(dict(r,unit=x['unit']+1)))
                    self.assertEqual(bool(x['cfd_lots']),s=='THYAO')
    def test_separate_spec(self):
        with patch.dict(b.SPEC,{'THYAO':(100,1,10000)}):
            x=b.size('THYAO',350,1,2,1/50)
            self.assertEqual(x['unit'],100*x['cfd_lots'])
    def test_full_delayed_plan(self):
        import strategy,chart
        bars=[[self.t-(121-i)*900,339,341,338,340,100] for i in range(120)]
        q=b.Delayed((self.t-900,340,bars))
        with patch.object(radar,'db',dict(providers={}),create=True),patch('quality.setup',return_value=None):
            plan,_=radar.build_plan('THYAO','Kısa','',self.t,q,{'USDTRY':52},bars,'M15',dict(sign=1,level=339,atr=2),self.fail)
        self.assertTrue(strategy.verify_plan(plan))
        self.assertTrue(plan['delayed'])
        self.assertIsNone(radar.refresh_entry(plan,bars,q,{},[],self.t))
        plan.update(supply=[342,344],demand=[337,338],score=82,support=337,resistance=344)
        self.assertNotIn('lot',publish.caption(plan))
        self.assertTrue(chart.draw(plan,bars).startswith(b'\x89PNG'))
