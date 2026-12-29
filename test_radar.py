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
        self.assertEqual(Image.open(io.BytesIO(chart.draw(r,b,True))).size,(1500,1460))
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
        self.assertTrue(allowed(rows,'WTI','Kısa',now))
        self.assertFalse(allowed(rows+rows[:7],'WTI','Kısa',now))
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
    def test_tp(self):
        r=dict(symbol='XAUUSD',cursor=5,start=5,end=500,tp=105,sl=95,sign=1,gain=500,message=13)
        with patch.object(radar,'send') as post:
            quotes={'XAUUSD':(10,106,[[10,106,106,106,106,0]])}
            radar.follow(r,20,quotes)
            radar.follow(r,30,quotes)
            post.assert_called_once()
            self.assertEqual(r['result'],'TP')
    def test_silent(self):
        for high,low,expected in [(105,94,'Belirsiz'),(103,94,'SL'),(103,99,'Süre doldu')]:
            r=dict(symbol='WTI',cursor=5,start=5,end=500,tp=105,sl=95,sign=1)
            with patch.object(radar,'send') as post,patch.object(radar.market,'yahoo',return_value=(0,0,[[0,100,100,100,100,0]]+[[t,100,high,low,100,0] for t in range(60,480,60)])):
                radar.follow(r,510,{})
                post.assert_not_called()
                self.assertEqual(r['result'],expected)
    def test_contract(self):
        self.assertEqual(radar.market.contract('EURUSD',1.1,{}),(100000,5,1))
        self.assertEqual(radar.market.contract('XAUUSD',3000,{}),(100,2,1))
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

    def test_directions(self):
        r,_=sample()
        self.assertIn('BUY ⬆️',publish.caption(r))
        r.update(sign=-1,tf='H1')
        self.assertIn('SELL ⬇️',publish.caption(r))
        self.assertIn('Vade: Kısa',publish.caption(r))
    def test_prices(self):
        import market
        self.assertTrue(market.sane('EURUSD',1.08,{'EUR':.93,'USD':1}))
        self.assertFalse(market.sane('EURUSD',1.8,{'EUR':.93,'USD':1}))
        self.assertEqual(market.frame('XAUUSD','Kısa'),'H1')
        self.assertEqual(market.frame('EURUSD','Kısa'),'M15')
        self.assertEqual(market.frame('THYAO','Kısa'),'M30')
        with patch.object(market,'_chart',side_effect=[OSError(),(1,2,[])]) as f:
            self.assertEqual(market.yahoo('USDJPY','M1')[1],2)
            self.assertEqual(f.call_count,2)
    def test_archive(self):
        import market
        a={}
        rows={'XAGUSD':[[1,10,10,10,10,0],[100,9,9,9,9,0]]}
        market.archive(rows,a)
        rows['XAGUSD'].append([200,12,12,12,12,0])
        market.archive(rows,a)
        self.assertEqual(a['XAGUSD'],[[0,10,12,9,12,0]])
        self.assertEqual(len(market.calendar_bars(a['XAGUSD'],'MN1')),1)
    def test_publishers(self):
        import news
        self.assertEqual(news.publisher('Fed'),news.publisher('Fed konuşmaları'))
        self.assertGreater(len(news.CATALOG),70)
        self.assertEqual(len(news.CATALOG),len({u for n,u in news.CATALOG}))
        self.assertIsNone(context('XAUUSD',[(9000,'Fed','Fed rate decision','a'),(9200,'Fed konuşmaları','Speech','b')],15000))
    def test_buffer(self):
        import os
        with patch.dict(os.environ,RADAR_BUFFER_KEY='test',RADAR_BUFFER_ORG='abc',RADAR_X_CHANNEL='fixture'),patch.object(publish.httpx,'post') as post:
            post.return_value.json.side_effect=[dict(id='im',status='ready'),{'data':{'createPost':{'post':{'id':'post'}}}}]
            self.assertEqual(publish.mirror('test',b'png'),'post')
            self.assertEqual(post.call_args.kwargs['json']['variables']['input']['assets'][0]['image']['id'],'im')

if __name__=='__main__':
    unittest.main()
