import unittest
from types import SimpleNamespace
from reconcile import replay,index_bars

class RecoveryTests(unittest.TestCase):
    def setUp(self):
        self.r=dict(symbol='TEST',start=0,cursor=60,gap_at=60,gap=True,result='Belirsiz',
                    closed=120,end=1800,sign=1,tp=105,sl=95)
        self.sessions=SimpleNamespace(session=lambda s,t:(0,86400))
    def run_bars(self,minutes=(),wide=(),until=1800):
        frames={60:index_bars(minutes,60,until),300:index_bars(wide,300,until)}
        result=replay(self.r,frames,until,self.sessions)
        return (result or self.r).get('result')
    def test_late_tp(self):
        self.assertEqual(self.run_bars(wide=[[0,100,104,99,100,0],[300,100,106,99,103,0]]),'TP')
    def test_sl_before_tp(self):
        self.assertEqual(self.run_bars([[60,100,101,94,96,0],[120,96,106,96,106,0]]),'SL')
    def test_sell(self):
        self.r.update(sign=-1,tp=95,sl=105)
        self.assertEqual(self.run_bars([[60,100,101,94,96,0]]),'TP')
    def test_missing_first(self):
        self.assertEqual(self.run_bars([[120,100,106,99,103,0]]),'Belirsiz')
    def test_same_minute(self):
        self.assertEqual(self.run_bars([[60,100,106,94,100,0]]),'Belirsiz')
    def test_after_expiry(self):
        self.r['end']=100
        self.assertEqual(self.run_bars([[60,100,106,99,103,0]]),'Belirsiz')
    def test_expired(self):
        self.r['end']=210
        self.assertEqual(self.run_bars(wide=[[0,100,101,99,100,0]]),'Süre doldu')
    def test_open(self):
        self.assertIsNone(self.run_bars([[60,100,101,99,100,0]],until=130))
    def test_before_entry(self):
        self.r['start']=45
        self.assertEqual(self.run_bars(wide=[[0,100,106,99,103,0]]),'Belirsiz')
    def test_not_yet_closed(self):
        self.assertEqual(self.run_bars([[60,100,106,99,103,0]],until=100),'Belirsiz')
    def test_conflicting_feed(self):
        self.assertEqual(self.run_bars([[120,100,101,94,100,0]],[[0,100,104,98,101,0],[300,100,106,99,103,0]]),'Belirsiz')
