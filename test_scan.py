import unittest
from unittest.mock import patch
import radar,market,feeds_v5

class Scan(unittest.TestCase):
    def test_fresh_secondary_and_closed_chart(self):
        rows=[[900,1,1,1,1,0],[1800,1,1,1,1,0]]
        db=dict(samples={},providers={},fallback_bars={})
        with patch('time.time',return_value=1900),patch.object(market,'yahoo',return_value=(1500,2,rows)),patch.object(feeds_v5,'swiss',return_value=(1890,1)):
            self.assertEqual(feeds_v5.quote('EURUSD',db),(1890,1,rows[:1]))
        with patch('time.time',return_value=1900),patch.object(market,'yahoo',return_value=(1500,2,rows)),patch.object(feeds_v5,'swiss',return_value=None):
            self.assertIsNone(feeds_v5.quote('EURUSD',db))
    def test_m1_separate_from_h1(self):
        rows=[[t,1,1,1,1,0] for t in (60000,60060)]
        db=dict(samples={'XAUUSD':rows},hourly={'XAUUSD':rows*100})
        with patch.object(feeds_v5,'daily_minutes',return_value=rows):
            feeds_v5.refresh_minutes(db,60062)
            feeds_v5.refresh_minutes(db,60062)
        self.assertEqual(db['spot_m1']['XAUUSD'],rows[:1])
    def test_scan_due(self):
        self.assertFalse(radar.scan_due({'heartbeat':1000},1539))
        self.assertTrue(radar.scan_due({'scan_start':1000,'heartbeat':1160},1600))
    def test_reasons(self):
        for rows,reason in [([], 'eksik_mum'),([[1]]*100,'eski_mum')]:
            with patch.object(radar,'db',{},create=True),patch('recovery.candles',return_value=rows):
                errors=[]
                self.assertIsNone(radar.candidate('EURUSD','Kısa','',5000,{},{},lambda *x:errors.append(x)))
                self.assertEqual(errors,[('EURUSD','Kısa',reason)])

class Recovery(unittest.TestCase):
    def test_no_partial_candles(self):
        import recovery
        rows=[[t,1,2,1,2,1] for t in range(0,1800,300)]
        self.assertEqual(recovery.resample(rows,300,900,1799),[[0,1,2,1,2,3]])
        self.assertFalse(recovery.resample(rows[1:],300,900,1799))

    def test_backup_chart(self):
        import recovery
        rows=[[t,1,2,1,2,1] for t in range(0,90000,300)]
        q={'EURUSD':(90000,1,[])}
        with patch.object(market,'yahoo',return_value=(90000,1,rows)):
            b=recovery.candles('EURUSD','M15',90000,q,{})
        self.assertEqual(len(b),100)
        self.assertEqual(q['EURUSD'][2],b)

    def test_third_price_route(self):
        import recovery
        with patch('time.time',return_value=1000),patch.object(market,'yahoo',side_effect=[OSError(),(699,1,[]),(980,2,[])]):
            self.assertEqual(recovery.alternate('EURUSD',1000)[0],(980,2,[]))

    def test_image_fallback(self):
        import recovery
        def broken(*args):raise OSError()
        r=dict(symbol='USDJPY',tf='M15',sign=1,entry=3,tp=4,sl=2,score=71)
        self.assertTrue(recovery.picture(broken,r,[[0,3,4,2,3,0]]*100).startswith(b'\x89PNG'))

    def test_uncertain_delivery_no_retry(self):
        import publish,os
        with patch.dict(os.environ,RADAR_TOKEN='test',RADAR_CHAT='123'),patch.object(publish.httpx,'post',side_effect=publish.httpx.ReadTimeout('unknown')) as post:
            with self.assertRaises(publish.httpx.ReadTimeout):publish.telegram('test')
            self.assertEqual(post.call_count,1)
