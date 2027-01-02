"""Offline feed failure and identity tests; no trade, network or publication."""
import unittest,time,json
from datetime import datetime,timezone
from unittest.mock import patch
import reserve_feed as rf,market,feeds_v5,bist_feed,allocation,metalfeed,macro6

class Reserve(unittest.TestCase):
    def setUp(self):
        self.now=1800000000
        mock=patch.object(time,'time',return_value=self.now)
        mock.start()
        self.addCleanup(mock.stop)
        self.db={'samples':{},'providers':{}}
        self.stamp=datetime.fromtimestamp(self.now-5,timezone.utc).isoformat()

    def test_crypto_feed_to_chart(self):
        data=[[self.now-i*900,99,102,101,100,3] for i in range(150)]
        with patch.object(market,'yahoo',side_effect=TimeoutError),patch.object(market,'read',side_effect=[
                dict(price='100',bid='99.9',ask='100.1',time=self.stamp),data]):
            t,p,bars=feeds_v5.quote('SOL-USD',self.db)
        self.assertEqual((t,p,len(bars)),(self.now-5,100,149))
        self.assertEqual(bars[-1],[self.now-900,101,102,99,100,3])
        self.assertEqual(self.db['providers']['SOL-USD'],'Coinbase USD')

    def test_kraken(self):
        raw={'error':[],'result':{'XXBTZUSD':[['32000','1',self.now-1]],'last':'abc'}}
        with patch.object(market,'read',side_effect=[TimeoutError,raw]):
            self.assertEqual(rf.quote('BTC-USD')[0][1],32000)
        with patch.object(market,'read',side_effect=[TimeoutError,raw,TimeoutError]):
            self.assertIsNone(rf.quote('ETH-USD')[0])

    def test_stale_future_bad(self):
        for t,p in [(self.now-301,100),(self.now+1,100),(self.now,0),(self.now,float('nan')),(self.now,80)]:
            with patch.object(rf,'routes',return_value=[('x',lambda:(t,p,[]))]):
                self.assertIsNone(rf.quote('SOL-USD',reference=100)[0])

    def test_gapped_history(self):
        data=[[self.now-i*900,99,102,101,100,3] for i in range(150) if i!=40]
        with patch.object(market,'read',side_effect=[data,TimeoutError]):
            self.assertFalse(rf.crypto_bars('ETH-USD','M15',self.now,100))

    def test_spark_identity(self):
        for s in ['THYAO','DAX','NASDAQ','SP500','WTI','BRENT','NATGAS','COFFEE','COCOA','COPPER','AAPL']:
            sym=market.source(s)
            meta=dict(symbol=sym,regularMarketTime=self.now-15,regularMarketPrice=52)
            raw=dict(spark=dict(result=[dict(symbol=sym,response=[dict(meta=meta)])]))
            with patch.object(market,'read',return_value=raw):
                self.assertEqual(rf.spark(s)[1],52)
                meta['symbol']='WRONG'
                self.assertIsNone(rf.spark(s))

    def test_bist_delay(self):
        q=(self.now-960,150,[])
        with patch.object(bist_feed.sessions,'session',return_value=(1,self.now+60)),patch.object(market,'_chart',side_effect=TimeoutError),patch.object(rf,'quote',return_value=(q,'backup')),patch.object(bist_feed,'midas',return_value=None):
            found=bist_feed.observe('THYAO',self.db)
            self.assertIsInstance(found,bist_feed.Delayed)
            self.assertEqual(found[0],q[0])

    def test_metal_fx(self):
        for s in ['XAUUSD','XPDUSD','XPTUSD','XAGUSD','USDJPY','EURUSD']:
            x=dict(timestamp=self.stamp,bid=100,ask=100.1,symbol=s,marketState='open',stale=False)
            with patch.object(market,'read',return_value=x):
                self.assertEqual(rf.quote(s)[0][1],100.05)
                x['marketState']='closed'
                self.assertIsNone(rf.biquote(s))
        with patch.object(market,'read',side_effect=OSError),patch.object(feeds_v5,'swiss',return_value=(self.now,.5)):
            self.assertEqual(rf.quote('EURUSD')[0][1],2)

    def test_spot_resample(self):
        rows=[[self.now-i*60,100,102,99,101,0] for i in range(1500,0,-1)]
        db={'metal_frames':{'XAGUSD':{'M1':rows}}}
        self.assertEqual(len(metalfeed.closed(db,'XAGUSD','M15',self.now,101)),100)
        rows.pop()
        self.assertFalse(metalfeed.closed(db,'XAGUSD','M15',self.now,101))

    def test_rankings(self):
        raw=json.dumps([dict(rank=i,symbol='A'+str(i)) for i in range(1,51)])
        with patch.object(allocation,'get',side_effect=[OSError,ValueError,raw]):
            self.assertEqual(allocation.coins()[-1],'A50-USD')

    def test_budget(self):
        token=market.budget.set(time.monotonic()-1)
        try:
            with patch.object(market,'read') as request:
                self.assertIsNone(rf.quote('BTC-USD')[0])
                request.assert_not_called()
        finally:market.budget.reset(token)

    def test_bls(self):
        series=dict(seriesID='LNS14000000',data=[dict(year='2026',period='M'+str(i),value='4') for i in [10,11,12]])
        with patch.object(market,'read',side_effect=[TimeoutError,dict(Results=dict(series=[series]))]):
            self.assertEqual(macro6.release(dict(name='Unemployment Rate',ccy='USD',t=self.now)),(.04,.04))

    def test_compact(self):
        q=(self.now,34,[[self.now-60,34,35,33,34,1]])
        with patch.object(market,'_chart',side_effect=[TimeoutError,TimeoutError,q]):
            self.assertEqual(market.yahoo('WTI','M1'),q)

    def test_daily_reference(self):
        import io
        from datetime import date
        day=date.today().isoformat()
        xml=f'<ECB><Cube time="{day}"><Cube currency="USD" rate="1.25"/><Cube currency="JPY" rate="150"/></Cube></ECB>'
        with patch.object(market,'read',side_effect=TimeoutError),patch('urllib.request.urlopen',return_value=io.BytesIO(xml.encode())):
            self.assertEqual(market.reference(),{'USD':1,'EUR':.8,'JPY':120})

    def test_nasdaq_time(self):
        from zoneinfo import ZoneInfo
        dt=datetime.fromtimestamp(self.now,ZoneInfo('America/New_York'))
        stamp=dt.strftime('%b %d, %Y %I:%M %p ET')
        data=dict(data=dict(symbol='AAPL',marketStatus='Open',primaryData=dict(isRealTime=True,lastTradeTimestamp=stamp,lastSalePrice='$125.01')))
        with patch.object(market,'read',return_value=data):
            self.assertEqual(rf.quote('AAPL')[0][1],125.01)
            data['data']['primaryData']['isRealTime']=False
            self.assertIsNone(rf.quote('AAPL')[0])

    def test_all_unavailable(self):
        with patch.object(market,'read',side_effect=TimeoutError),patch.object(market,'yahoo',side_effect=TimeoutError):
            self.assertIsNone(feeds_v5.quote('BTC-USD',self.db))
            self.assertNotIn('BTC-USD',self.db['providers'])
