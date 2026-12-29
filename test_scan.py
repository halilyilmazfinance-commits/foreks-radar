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

class Horizon(unittest.TestCase):
    def test_rotating_symbols_cover_every_horizon(self):
        for first in (0,1):
            terms=[radar.scan_terms(i,False)[1] for i in range(first,8,2)]
            self.assertEqual(terms,['Orta','Uzun','3 ay','6 ay'])

    def test_complete_standard_signal(self):
        from contextlib import ExitStack
        from test_radar import sample
        from datetime import datetime,timezone
        import v6
        now=datetime(2026,12,29,10,tzinfo=timezone.utc).timestamp()
        _,rows=sample()
        # A clean breakout fixture without the earlier pair of swing highs.
        rows[77][2]+=1.0
        bars=[[now-(len(rows)-i)*3600,*x[1:]] for i,x in enumerate(rows)]
        db=dict(records=[],samples={},hourly={'XAUUSD':bars},providers={})
        def quote(s):
            if s=='XAUUSD':
                db['providers'][s]='fixture'
                return now,bars[-1][4],[]
        with ExitStack() as stack:
            stack.enter_context(patch.object(radar,'live',False,create=True))
            stack.enter_context(patch.object(radar,'db',db,create=True))
            stack.enter_context(patch('builtins.print'))
            for obj,attr,val in [(radar.time,'time',now),(market,'reference',{}),(radar.events,'refresh',{}),
                                 (feeds_v5,'warm',None),(feeds_v5,'drivers',{'DXY':1,'ABD 10Y':1}),
                                 (radar.news,'scan',[(now-4000,'example1','gold','https://example.org'),(now-3800,'example2','price','https://example.net')]),
                                 (v6,'trends',dict.fromkeys(v6.FRAMES,1))]:
                stack.enter_context(patch.object(obj,attr,return_value=val))
            stack.enter_context(patch.object(radar,'fetch',side_effect=quote))
            stack.enter_context(patch.object(radar.selection,'ready',return_value=True))
            post=stack.enter_context(patch.object(radar,'send'))
            radar.run()
            self.assertEqual(post.call_count,1)
            self.assertIn('İşlem Kalitesi: 75/100 ⭐',post.call_args.args[1])
            self.assertTrue(post.call_args.args[2].startswith(b'\x89PNG'))

    def test_horizon_filter(self):
        import v6
        for term,tf in [('Kısa','M5'),('Orta','H1'),('Uzun','H4'),('3 ay','D1'),('6 ay','W1')]:
            r=dict(axes=dict.fromkeys(v6.FRAMES,1),term=term,sign=1,body=.5,entry=100,level=99,atr=1,flags={'sweep':False})
            r['axes']['M5']=-1
            if term!='Kısa':self.assertEqual(v6.align(r),'Anlık')
            r['axes'][tf]=-1
            self.assertEqual(v6.align(r),'Geri çekilme bekle')
    def test_previous_month(self):
        import v6
        db={'hourly':{},'samples':{'XAUUSD':[[1,100,100,100,100,0]]}}
        with patch.object(v6,'history',side_effect=[[],[[1,100,100,100,100,0]]]):
            v6.backfill(db,1798541000)
        self.assertEqual(len(db['hourly']['XAUUSD']),1)

    def test_reprice_guards(self):
        from test_radar import sample
        import v5,v6
        x,b=sample()
        now=x['start']
        self.assertEqual(radar.refresh_entry(x,b,None,{},[],now),'son_fiyat_yok')
        with patch.object(radar,'db',{'providers':{}},create=True),patch.object(radar.sessions,'ready',return_value=True):
            r=radar.build_plan('XAUUSD','Kısa','',now,(now,x['entry'],[]),{},b,'M15',v5.features(b),self.fail)[0]
            r.update(axes=dict.fromkeys(v6.FRAMES,1),drivers={'a':1,'b':1},risk_penalty=0)
            p=r['entry']
            self.assertEqual(radar.refresh_entry(r,b,(now+1,r['tp'],[]),{},[],now+1),'seviye_geçildi')
            self.assertEqual(radar.refresh_entry(r,b,(now+1,p+2*r['atr'],[]),{},[],now+1),'son_sapma')
            fresh=p+.12*r['atr']
            self.assertIsNone(radar.refresh_entry(r,b,(now+1,fresh,[]),{},[],now+1))
            self.assertEqual(r['entry'],round(fresh,2))
            self.assertGreaterEqual(r['score'],70)

    def test_spot_archive(self):
        import recovery
        now=360000
        b=[[i*3600,100,102,99,101,0] for i in range(100)]
        for price,expected in [(101,100),(115,0)]:
            db={'samples':{'XAUUSD':[[now,101,101,101,101,0]]},'hourly':{}}
            with patch('time.time',return_value=now),patch.object(market,'yahoo',return_value=(now,price,b)):
                recovery.spot_archive(db,now)
            self.assertEqual(len(db['hourly'].get('XAUUSD',[])),expected)
