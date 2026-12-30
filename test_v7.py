import unittest,json
from copy import deepcopy
import radar,v7
from strategy import day

class Seven(unittest.TestCase):
    def setUp(self):
        self.r=dict(symbol='DAX',entry=100,sl=90,tp=110,start=120,end=720,sign=1,digits=2,cost_r=.05,atr=6)
        self.trials={x['mode']:x for x in v7.experiments(self.r)}
    def test_independent(self):
        old=deepcopy(self.r)
        v7.audit(self.r,[])
        self.assertEqual(len(self.trials),7)
        self.assertEqual(old,self.r)
        self.assertTrue(all(x['shadow'] and 'message' not in x for x in self.trials.values()))
    def test_trail(self):
        x=self.trials['İz süren']
        v7.advance(x,[(120,100,108,92,106,0)],180,radar.outcome)
        self.assertEqual(x['sl'],103)
        v7.advance(x,[(180,104,108,101,102,0)],240,radar.outcome)
        self.assertEqual(x['net_r'],.25)
    def test_short(self):
        x=list(v7.experiments(dict(self.r,sl=110,sign=-1)))[0]
        v7.advance(x,[(120,100,102,91,95,0)],180,radar.outcome)
        self.assertEqual(x['net_r'],.7)
    def test_ambiguous(self):
        x=self.trials['0,75R']
        v7.advance(x,[(120,100,112,85,105,0)],180,radar.outcome)
        self.assertEqual(x['result'],'Belirsiz')
    def test_half(self):
        x=self.trials['Yarı kapama']
        v7.advance(x,[(120,100,106,99,105,0),(180,105,105,89,92,0)],240,radar.outcome)
        self.assertEqual(x['net_r'],-.3)
    def test_health(self):
        t=1798634167
        db=dict(heartbeat=t,records=[],health=dict(news=2,fresh=1,selection=dict(checked=1,eligible=1)))
        for i in range(50):v7.scan(db,t)
        self.assertEqual(v7.review(db)['days'],0)
        for i in range(33):v7.scan(db,t-900*i)
        self.assertEqual(v7.review(db)['days'],1)
        self.assertFalse(v7.review(db)['ready'])
        json.dumps(db)
    def test_stress(self):
        self.assertEqual(v7.metrics([dict(result='TP',net_r=.1,cost_r=.2)])['stress'],-.1)
    def test_escape(self):
        self.assertNotIn('<bad>',v7.section(dict(heartbeat=10,records=[],last_pool=dict(best=[dict(symbol='<bad>')]))))
    def test_half_same_minute(self):
        x=self.trials['Yarı kapama']
        v7.advance(x,[(120,100,111,99,110,0)],180,radar.outcome)
        self.assertEqual(x['net_r'],.7)
    def test_half_ambiguous(self):
        x=self.trials['Yarı kapama']
        v7.advance(x,[(120,100,106,89,95,0)],180,radar.outcome)
        self.assertEqual(x['result'],'Belirsiz')
