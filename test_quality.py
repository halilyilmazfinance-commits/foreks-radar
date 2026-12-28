from unittest import TestCase
from datetime import datetime
from unittest.mock import patch
import radar,quality,events
from test_radar import sample

class QualityChecks(TestCase):
    def test_backup(self):
        calendar={}
        t,title=events.BLS_FALLBACK[0]
        events.fallback(calendar,t-1200)
        self.assertEqual(events.blocked(calendar,t-1200),title)
        online={'BLS':{'time':t,'rows':[(t,'Güncel')]}}
        events.fallback(online,t)
        self.assertEqual(online['BLS']['rows'][0][1],'Güncel')
        events.fallback(calendar,events.BLS_FALLBACK[-1][0]+86400)
        self.assertNotIn('BLS',calendar)

    def test_timezones(self):
        rows=list(events.bls('BEGIN:VEVENT\nSUMMARY:Employment Situation\nDTSTART;TZID=US-Eastern:20270702T083000\nEND:VEVENT'))
        self.assertEqual(datetime.fromtimestamp(rows[0][0],events.NY).utcoffset().total_seconds(),-14400)
        self.assertEqual(events.blocked({'BLS':{'rows':rows,'time':rows[0][0]-3600}},rows[0][0]-600),'Employment Situation')

    def test_fed(self):
        html='2027 FOMC Meetings<div class="fomc-meeting__month"><strong>January</strong></div><div class="fomc-meeting__date">26-27*</div>'
        stamp,title=next(events.fomc(html))
        self.assertEqual(datetime.fromtimestamp(stamp,events.NY).day,27)
        self.assertEqual(events.blocked({'Fed':{'time':stamp,'rows':[(stamp,title)]}},stamp+4000),'FOMC')

    def test_duplicated_headlines(self):
        headlines=[(10,'Reuters','Fed cuts rates','a'),(10,'Reuters','Fed cuts rates by 25 bps','b')]
        self.assertEqual(events.bias('EURUSD',headlines,100)[0],0)
        headlines.append((12,'CNBC','US Fed cuts rates by 25 bps','c'))
        self.assertEqual(events.bias('EURUSD',headlines,100)[0],1)
        self.assertEqual(events.bias('USDJPY',headlines,100)[0],-1)
        self.assertEqual(events.bias('WTI',headlines,100)[0],0)
        headlines.append((14,'Fed','Fed raises rates','d'))
        self.assertTrue(events.bias('EURUSD',headlines,100)[2])

    def test_rumour(self):
        self.assertEqual(events.bias('WTI',[(1,'a','OPEC cuts output?','x'),(2,'b','OPEC cuts output','y')],10)[0],0)

    def test_concentration(self):
        a=[dict(symbol='WTI',sign=1,start=0)]
        self.assertFalse(quality.portfolio(a,'BRENT',1,10))
        self.assertTrue(quality.portfolio(a,'EURUSD',1,10))
        a=[dict(symbol='EURUSD',sign=-1),dict(symbol='USDJPY',sign=1)]
        self.assertFalse(quality.portfolio(a,'USDCHF',1,10))

    def test_brake(self):
        rows=[dict(symbol='WTI',sign=1,start=3000,closed=4000,result='SL')]*3
        self.assertFalse(quality.portfolio(rows,'EURUSD',1,5000))
        self.assertFalse(quality.portfolio(rows[:1],'WTI',1,5000))
        self.assertTrue(quality.portfolio(rows,'WTI',1,98000))

    def test_return(self):
        a=[dict(result='SL',closed=1,net_r=-1.1),dict(result='TP',closed=2,net_r=.9),dict(result='Belirsiz')]
        report=quality.report(a)
        self.assertEqual(report['max_dd_r'],1.1)
        self.assertEqual(report['mean_r'],-.1)
        self.assertEqual(report['tp_all'],.3333)

    def test_cost_gate(self):
        r,b=sample()
        self.assertIsNone(quality.setup(b,r,r,abs(r['entry']-r['sl'])))
        self.assertAlmostEqual(quality.friction('EURUSD',1),.00012)

    def test_shadow_silent(self):
        r=dict(symbol='XAUUSD',shadow=True,entry=100,sl=95,tp=105,sign=1,start=1,cursor=1,end=500,cost_r=.1)
        with patch.object(radar,'send') as p:
            radar.follow(r,100,{'XAUUSD':(88,106,[[88,106,106,106,106,0]])})
            p.assert_not_called()
            self.assertEqual(r['net_r'],.9)
    def test_missing_data(self):
        r=dict(symbol='WTI',entry=100,sl=95,tp=105,sign=1,start=1,cursor=1,end=500)
        self.assertEqual(radar.outcome(r,[],510),'Belirsiz')
        self.assertEqual(radar.outcome(r,[[300,100,107,99,106,0]],510),'Belirsiz')
