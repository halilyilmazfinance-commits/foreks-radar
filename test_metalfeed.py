import unittest
from unittest.mock import patch
from datetime import datetime,timezone
import metalfeed as m, recovery, selection, strategy, radar, quality, market

class Metals(unittest.TestCase):
    now=1798502400
    def payload(self,s='XAUUSD',tf='H1'):
        dt=market.SECONDS.get(tf,60)
        bars=[dict(openTime=datetime.fromtimestamp(self.now-i*dt,timezone.utc).isoformat(),
                    open=100,high=101,low=99,close=100,tickVolume=7,isOpen=i==0) for i in range(151)]
        return dict(symbol=s,interval=m.INTERVALS[tf],bars=bars)
    def test_frames(self):
        for s in m.METALS:
            db={'metal_frames':{s:{}}}
            for tf in m.INTERVALS:
                src=self.payload(s,tf)
                b=m.parse(src,s,tf,self.now,100)
                self.assertEqual(len(b),150)
                self.assertLess(b[-1][0],self.now)
                db['metal_frames'][s][tf]=b
                if tf!='M1':
                    self.assertEqual(recovery.candles(s,tf,self.now,{s:(self.now,100,[])},db),b)
            self.assertEqual(len(selection.scans(s,['Kısa','Orta'])),5)
    def test_bad_source(self):
        for k,v in [('symbol','GC=F'),('interval','5m')]:
            with self.assertRaises(ValueError):m.parse(dict(self.payload(),**{k:v}),'XAUUSD','H1',self.now,100)
        for k,v in [('high',80),('close',float('nan')),('tickVolume',-1),('openTime','2026-01-01')]:
            src=self.payload()
            src['bars'][2][k]=v
            with self.assertRaises(ValueError):m.parse(src,'XAUUSD','H1',self.now,100)
    def test_stale_gap_duplicate(self):
        src=self.payload()
        with self.assertRaises(ValueError):m.parse(src,'XAUUSD','H1',self.now+3600,100)
        with self.assertRaises(ValueError):m.parse(src,'XAUUSD','H1',self.now,80)
        src['bars'].append(src['bars'][1])
        with self.assertRaises(ValueError):m.parse(src,'XAUUSD','H1',self.now,100)
    def test_spread(self):
        q=(self.now,41.45,[])
        data=dict(symbol='XAGUSD',bid=41.444,ask=41.456,marketState='open',stale=False,
                  timestamp=datetime.fromtimestamp(self.now,timezone.utc).isoformat())
        with patch('time.time',return_value=self.now),patch.object(market,'read',return_value=data):
            t=m.tick('XAGUSD',q)
            db=dict(metal_ticks={'XAGUSD':t})
            self.assertEqual(m.cost(db,'XAGUSD',t,1),.014)
            self.assertEqual(m.cost(db,'XAGUSD',(self.now-1,t[1],[]),1),1)
            for bad in [(self.now,40,[]),(self.now-301,41.45,[])]:
                with self.assertRaises(ValueError):m.tick('XAGUSD',bad)
            data['stale']=True
            with self.assertRaises(ValueError):m.tick('XAGUSD',q)
    def test_recheck(self):
        r=dict(symbol='XAGUSD',quote=self.now,version=6,entry=41.45,sl=41.35,tp=41.55,
               tf='H1',bar=self.now-3600,atr=.1,cost_r=.14)
        q=(self.now,41.45,[])
        with patch('time.time',return_value=self.now),patch.object(radar.sessions,'ready',return_value=True):
            for spread,expected in [(.012,None),(.025,'son_maliyet')]:
                db=dict(metal_ticks={'XAGUSD':(self.now,41.45,spread)})
                self.assertEqual(radar.refresh_entry(r,[],q,{},[],self.now,db),expected)
