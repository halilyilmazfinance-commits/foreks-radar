from unittest import TestCase
from unittest.mock import patch,Mock
from test_radar import sample
import v5,radar,chart,publish,events,feeds_v5,market,quality
import os,time,lzma,struct

class V5(TestCase):
    def test_scores(self):
        self.assertEqual(sum(v5.WEIGHTS.values()),100)
        self.assertEqual([v5.grade(n) for n in [69,70,79,80,89,90,100]],['Ele','Standart','Standart','Güçlü','Güçlü','Elite','Elite'])
        r,b=sample()
        r.update(v5.features(b),version=5,unit=100,ref='Test',tf='H1')
        score=v5.score(r,0,{},0,True)
        self.assertEqual(score,sum(r['points'].values()))
        self.assertTrue(all(0<=n<=v5.WEIGHTS[k] for k,n in r['points'].items()))
        self.assertEqual(v5.score(r,0,{},3,True),score-3)
        self.assertEqual(r['points']['news'],0)
        self.assertNotIn('Risk/getiri',publish.caption(r))
        self.assertTrue(chart.draw(r,b,True).startswith(b'\x89PNG'))
        self.assertIsNone(v5.features(b+b[-1:]))
    def test_report(self):
        rows=[dict(symbol='AAPL',flags={'FVG':True},result='TP',hit=600,start=0,closed=605,net_r=1)]
        rep=v5.report(rows)
        self.assertEqual(rep['tp_minutes'],10)
        self.assertEqual(rep['features']['FVG']['True']['mean_r'],1)
    def test_issuer(self):
        items=[(1,'a','Apple beats earnings','a'),(2,'b','AAPL beats estimates','b')]
        self.assertEqual(events.issuer_bias('AAPL',items,10)[0],1)
        self.assertEqual(events.issuer_bias('NVDA',items,10)[0],0)
    def test_corr(self):
        data=[[i,0,0,0,i*i+1,0] for i in range(35)]
        q={k:(0,0,data) for k in ('EURUSD','GBPUSD')}
        records=[dict(symbol='GBPUSD',sign=1)]
        self.assertEqual(v5.penalty('EURUSD',1,q,records),10)
        self.assertEqual(v5.penalty('EURUSD',-1,q,records),0)
    def test_prices(self):
        db={'samples':{},'providers':{}}
        now=time.time()
        with patch.object(feeds_v5,'swiss',return_value=(now,100)),patch.object(market,'spot',return_value=(now,105,[])):
            self.assertIsNone(feeds_v5.quote('XAUUSD',db))
            self.assertFalse(db['samples'])
        with patch.object(feeds_v5,'swiss',return_value=(now,100)),patch.object(market,'spot',return_value=None):
            self.assertEqual(feeds_v5.quote('XAUUSD',db)[1],100)
            self.assertEqual(db['providers']['XAUUSD'],'Swissquote')
    def test_history(self):
        data=struct.pack('>IIIIIf',60,3000000,3001000,2999000,3002000,2)
        with patch('urllib.request.urlopen') as u:
            u.return_value.__enter__.return_value.read.return_value=lzma.compress(data)
            self.assertEqual(feeds_v5.daily_minutes('XAUUSD',0),[[60,3000,3002,2999,3001,0]])
    @patch.dict(os.environ,RADAR_CHAT='-11',RADAR_TOKEN='test')
    def test_delivery(self):
        with patch.object(publish.httpx,'post') as post:
            post.return_value.json.return_value={'ok':True,'result':{'chat':{'id':-11},'message_id':29,'reply_to_message':{'message_id':20}}}
            self.assertEqual(publish.telegram('test',parent=20),29)
            post.return_value.json.return_value={'ok':True,'result':{'chat':{'id':-22},'message_id':29}}
            with self.assertRaises(ValueError):publish.telegram('test')
            post.reset_mock()
            post.side_effect=publish.httpx.ReadTimeout('unknown')
            with self.assertRaises(publish.httpx.ReadTimeout):publish.telegram('test')
            post.assert_called_once()
    def test_pair(self):
        r=dict(message=123,regime='Trend',sign=-1,entry=100,sl=105,tp=95,digits=2,unit=100,fx=1)
        twin=v5.variant(r)
        self.assertEqual(twin['tp'],92)
        self.assertTrue(twin['shadow'])
        self.assertNotIn('message',twin)
        self.assertEqual(r['tp'],95)
    @patch('builtins.print',new=lambda *args,**kwargs:None)
    def test_routes(self):
        from contextlib import ExitStack
        from datetime import datetime,timezone
        now=datetime(2026,12,29,15,tzinfo=timezone.utc).timestamp()
        for score,baseline,public,shadow in [(69,True,0,0),(70,True,1,1),(79,True,1,1),(80,True,1,1),(91,False,0,2)]:
            with self.subTest(score=score,baseline=baseline),ExitStack() as stack:
                db={'records':[],'samples':{}}
                def mock(obj,key,val):
                    return stack.enter_context(patch.object(obj,key,return_value=val))
                stack.enter_context(patch.object(radar,'db',db,create=True))
                stack.enter_context(patch.object(radar,'live',False,create=True))
                mock(radar.time,'time',now)
                def fetch(s):
                    db['providers'][s]='test'
                    if s=='EURUSD':return now,100,[]
                stack.enter_context(patch.object(radar,'fetch',side_effect=fetch))
                mock(market,'reference',{})
                mock(feeds_v5,'warm',None)
                mock(feeds_v5,'drivers',{})
                mock(radar.news,'scan',[])
                mock(radar.news,'context','')
                mock(events,'refresh',{})
                mock(events,'blocked',None)
                mock(radar,'draw',b'png')
                mock(radar,'caption','test')
                post=mock(radar,'send',None)
                r=dict(symbol='EURUSD',term='Kısa',sign=1,price=100,entry=100,tp=105,sl=95,tf='M15',bar=now-900,
                       start=now,baseline=baseline,score=score,grade=v5.grade(score),quote=now,atr=2,regime='Trend',digits=2,unit=1,fx=1)
                mock(radar.selection,'ready',True)
                mock(radar,'candidate',(r,[]))
                mock(v5,'score',score)
                radar.run()
                self.assertEqual(post.call_count,public)
                self.assertEqual(len(db['shadow']),shadow)
