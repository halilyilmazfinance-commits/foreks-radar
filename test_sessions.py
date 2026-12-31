from datetime import datetime
from unittest import TestCase
from unittest.mock import patch
import quality, radar, sessions

def utc(v):
    return datetime.fromisoformat(v+'+00:00').timestamp()

close=utc('2026-12-18T21:00')
opening=utc('2026-12-21T14:30')

def record(sign=1):
    return dict(symbol='AAPL',sign=sign,entry=100,tp=100+5*sign,sl=100-5*sign,
                start=close-600,cursor=close,end=close+3600,message=77,gain=500)

class SessionTests(TestCase):
    def test_ready(self):
        for symbol,v,expected in [
            ('AAPL','2026-12-25T15:00',False),('AAPL','2026-12-24T19:00',False),
            ('AAPL','2026-12-28T15:00',True),('THYAO','2026-10-29T10:00',False),
            ('EURUSD','2026-12-18T21:15',False),('XAUUSD','2026-12-19T11:00',False),
            ('XAUUSD','2026-12-28T22:15',False),('DAX','2026-12-28T10:00',True)]:
            t=utc(v)
            with self.subTest(symbol=symbol,v=v):
                self.assertEqual(sessions.ready(symbol,(t,100,[]),t),expected)
    def test_stale(self):
        for q in [None,(opening-1,100,[]),(opening+1,100,[]),(opening,float('nan'),[])]:
            self.assertFalse(sessions.ready('AAPL',q,opening))
        self.assertFalse(sessions.ready('AAPL',(opening,100,[]),opening+301))
    def test_gap(self):
        for sign in [1,-1]:
            r=record(sign)
            self.assertIsNone(radar.outcome(r,[],close+86400))
            rows=[[opening,100+7*sign,108,91,100,1]]
            with patch.object(radar,'live',True,create=True),patch.object(radar,'db',{},create=True),patch.object(radar,'save'),patch.object(radar,'telegram',return_value=90) as reply:
                for _ in range(2):radar.follow(r,opening+600,{},dict(AAPL=rows))
                self.assertEqual(r['result'],'TP')
                reply.assert_called_once()
                self.assertEqual(reply.call_args.args[2],77)
                self.assertIn('TP oldu',reply.call_args.args[0])
    def test_gap_stop(self):
        r=record()
        self.assertEqual(radar.outcome(r,[[opening,93,108,92,101,1]],opening+60),'SL')
    def test_incomplete(self):
        for offset in [60,600]:
            r=record()
            self.assertEqual(radar.outcome(r,[[opening+offset,106,107,99,100,1]],opening+900),'Belirsiz')
    def test_no_extension(self):
        r=record()
        self.assertEqual(radar.outcome(r,[[opening,100,108,99,107,1]],opening+60),'Süre doldu')
    def test_no_cap(self):
        rows=[dict(symbol='AAPL',sign=1,start=1)]*10
        self.assertTrue(quality.portfolio(rows,'WTI',1,5000))
    def test_spot(self):
        r=record(-1)
        r.update(symbol='XAUUSD',cursor=close+3300,end=close+7200)
        t=utc('2026-12-20T23:10')
        self.assertEqual(radar.outcome(r,[[t,92,92,92,92,0]],t,0),'TP')
