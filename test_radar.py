import unittest,random,io
from unittest.mock import patch,Mock
from strategy import *
from news import context
import chart,radar,publish
from PIL import Image

def sample():
    rng=random.Random(39)
    bars=[]
    p=3500
    for i in range(1200):
        last=p
        p+=rng.uniform(-1.4,1.65)
        bars.append([1767600000+i*900,last,max(p,last)+.3,min(p,last)-.3,p,100+i%43])
        a=analyse(bars[-150:])
        if a and a['sign']==1:
            plan=levels(p,.05,a,.01,2,lambda v:(v-p)*100)
            if plan:
                return dict(**a,**plan,term='Kısa',symbol='XAUUSD',start=bars[-1][0]+900,
                            eta='6–12 saat',news=''),bars[-150:]
    raise AssertionError()

class Tests(unittest.TestCase):
    def test_plan(self):
        r,b=sample()
        self.assertAlmostEqual(r['gain'],500,delta=1)
        self.assertGreater(r['entry'],r['sl'])
        self.assertIn(publish.WARNING,publish.caption(r))
        self.assertEqual(Image.open(io.BytesIO(chart.draw(r,b,True))).size,(1440,1120))
    def test_short(self):
        a=dict(atr=2,level=101,sign=-1)
        r=levels(100,.1,a,.1,1,lambda p:(100-p)*100)
        self.assertEqual((r['tp'],r['sl']),(95,105))
        self.assertIsNone(levels(100,2,a,.1,1,lambda p:(100-p)*100))
    def test_wrong_size(self):
        r=levels(100,.05,dict(atr=1,level=99.8,sign=1),.01,2,lambda p:p-100)
        self.assertEqual(r['gain'],4)
    def test_limits(self):
        now=1767628800
        rows=[dict(symbol=str(i),term='Kısa',start=now-3000) for i in range(13)]
        self.assertFalse(allowed(rows,'WTI','Kısa',now))
        self.assertTrue(allowed(rows,'WTI','Orta',now))
        self.assertFalse(allowed(rows,'1','Uzun',now))
        self.assertFalse(allowed(rows,'WTI','Uzun',now-2900))
        self.assertFalse(allowed(rows+rows,'WTI','Uzun',now))
    def test_bid_ask(self):
        r=dict(cursor=1000,end=4,tp=105,sl=95,sign=1)
        self.assertEqual(resolve(r,[(999,106,107),(2000,104,105),(3000,94,95),(3500,106,107)])[0],'SL')
        r.update(sign=-1,tp=95,sl=105)
        self.assertEqual(resolve(r,[(2000,95,96),(3000,94,95)])[0],'TP')
        self.assertIsNone(resolve(r,[(5000,94,95)]))
    def test_news(self):
        items=[(9900,'Fed','Fed rate decision','https://example.org'),(9800,'ECB','Euro','https://example.org')]
        self.assertIsNone(context('XAUUSD',items,10000))
        self.assertIn('Fed',context('XAUUSD',items,13000))
        self.assertIsNone(context('XAUUSD',items,100000))
    def test_no_duplicate(self):
        r=dict(message=13,cursor=1000,end=70,tp=105,sl=95,sign=1,entry=100,
               symbol='WTI',name='WTI',digits=2)
        with patch.multiple(radar,mt=Mock(),live=True,save=Mock(),create=True),patch.object(radar,'telegram',return_value=14) as post:
            radar.mt.copy_ticks_range.return_value=[dict(time_msc=2000,bid=106,ask=107)]
            radar.mt.order_calc_profit.return_value=600
            radar.follow(r,4)
            radar.follow(r,5)
            post.assert_called_once()
            self.assertEqual(post.call_args.args[2],13)
            self.assertEqual(r['pnl'],600)
    def test_expiry(self):
        r=dict(message=13,cursor=1000,end=5,name='WTI',symbol='WTI')
        with patch.multiple(radar,mt=Mock(),send=Mock(),create=True):
            radar.mt.copy_ticks_range.return_value=[]
            with patch.object(radar,'save'):
                radar.follow(r,10)
            radar.send.assert_not_called()
            self.assertEqual(r['result'],'Süre doldu')
    def test_silent_stop_and_gap(self):
        for gap in [False,True]:
            r=dict(message=13,cursor=1000,end=70,tp=105,sl=95,sign=1,entry=100,
                   symbol='WTI',name='WTI',digits=2,gap=gap)
            with patch.multiple(radar,mt=Mock(),save=Mock(),send=Mock(),create=True):
                radar.mt.copy_ticks_range.return_value=[dict(time_msc=2000,bid=94,ask=95),
                                                       dict(time_msc=3000,bid=106,ask=107)]
                radar.follow(r,4)
                radar.follow(r,5)
                self.assertEqual(r['result'],'Belirsiz' if gap else 'SL')
                radar.send.assert_not_called()
                radar.save.assert_called_once()

    def test_calendar(self):
        start=datetime(2027,8,31,16,30,tzinfo=TR).timestamp()
        self.assertEqual(datetime.fromtimestamp(deadline('6 ay',start),TR),
                         datetime(2028,2,29,16,30,tzinfo=TR))
        self.assertEqual(day(deadline('3 ay',start)).isoformat(),'2027-11-30')
        self.assertEqual(deadline('Uzun',start),start+28*86400)

    def test_long_cap(self):
        now=datetime(2027,8,31,16,30,tzinfo=TR).timestamp()
        rows=[dict(symbol='WTI',term=t,start=now-4000) for t in ('3 ay','Uzun')]
        for term in LONG:
            self.assertFalse(allowed(rows,'EURUSD',term,now))
        self.assertTrue(allowed(rows,'EURUSD','Kısa',now))

    def test_buffer(self):
        import os
        with patch.dict(os.environ,RADAR_BUFFER_KEY='test',RADAR_BUFFER_ORG='abc',RADAR_X_CHANNEL='fixture'),patch.object(publish.httpx,'post') as post:
            post.return_value.json.side_effect=[dict(id='im',status='ready'),{'data':{'createPost':{'post':{'id':'post'}}}}]
            self.assertEqual(publish.mirror('test',b'png'),'post')
            self.assertEqual(post.call_args.kwargs['json']['variables']['input']['assets'][0]['image']['id'],'im')

if __name__=='__main__':
    unittest.main()
