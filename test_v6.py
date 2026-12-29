import unittest
from unittest.mock import patch
from test_sessions import record,opening,close
from test_radar import sample
import radar,v6,macro6,market,chart,publish,v5,panel6

class Checks(unittest.TestCase):
    def test_hole(self):
        for dt in (60,120,180):
            x=record()
            x.update(cursor=opening,start=opening,end=opening+3600)
            self.assertEqual(radar.outcome(x,[[opening+dt,106,107,99,102,0]],opening+600),'Belirsiz')
    def test_repair(self):
        a=[opening,100,101,94,96,1]
        b=[opening+60,106,108,102,107,2]
        x=record()
        x.update(cursor=opening,start=opening,end=opening+3600)
        with patch.object(market,'yahoo',return_value=(0,0,[b])),patch.object(market,'_chart',return_value=(0,0,[a,b])):
            self.assertEqual(radar.outcome(x,v6.m1('AAPL',opening,opening+180),opening+180),'SL')
    def test_spot_delay(self):
        x=record()
        x.update(symbol='XAUUSD',version=6)
        with patch.object(v6,'spot_history',return_value=[]),patch.object(radar,'send') as send:
            radar.follow(x,opening,{})
            send.assert_not_called()
    def test_trends(self):
        bars=[[i*300,1,1,1,i+1,0] for i in range(50)]
        self.assertIsNone(v6.direction(bars,'M5',14999))
        self.assertEqual(v6.direction(bars,'M5',15000),1)
    def test_cards(self):
        x,b=sample()
        x.update(v5.features(b),version=6,axes=dict.fromkeys(v6.FRAMES,1),unit=100,fx=1,cost_r=.04,tf='H1',ref='Demo')
        x['entry_mode']=v6.align(x)
        self.assertIsNone(v6.confidence(x,[]))
        self.assertEqual(x['aligned'],15)
        v5.score(x,0,{},0,True)
        self.assertGreater(x['points']['rr'],6)
        self.assertTrue(all(z['shadow'] and z['paired'] for z in v6.variants(x)))
        self.assertNotIn('MN1',publish.caption(x))
        self.assertLessEqual(len(publish.caption(x)),1024)
        self.assertTrue(chart.draw(x,b,True).startswith(b'\x89PNG'))
    def test_macro(self):
        self.assertAlmostEqual(macro6.number('-2.3%'),-.023)
        self.assertEqual(macro6.number('42K'),42000)
        self.assertIsNone(macro6.number('N/A'))
        r=dict(stars=3,ccy='USD',t=1000)
        self.assertTrue(macro6.context('EURUSD',[r],990,{'EURUSD':(990,100,[])})[0])
        macro6.context('EURUSD',[r],1010,{'EURUSD':(1010,102,[])})
        self.assertEqual(r['prices']['EURUSD']['return_pct'],2)
    def test_private(self):
        html=panel6.report(dict(heartbeat=opening,records=[],health=dict(fresh=3,news=6,pending=0,lag_seconds=10),secret='never-show'))
        self.assertNotIn('never-show',html)
        self.assertNotIn('https:',html)
