import unittest
from unittest.mock import patch
from contextlib import ExitStack
from datetime import datetime,timezone
import radar,market,v6,feeds_v5,selection,strategy
from test_radar import sample

class Pool(unittest.TestCase):
    def test_new_pool_for_each_of_twenty_three(self):
        start=datetime(2026,12,29,4,tzinfo=timezone.utc).timestamp()
        records=[]
        for turn in range(23):
            now=start+turn*1800
            pool={}
            for i,s in enumerate(strategy.SYMBOLS[turn:turn+20]):
                r=dict(symbol=s,tf='M15',term='Kısa',score=90-i,start=now)
                selection.record(pool,r)
                selection.record(pool,r)
                self.assertEqual(selection.ready(pool),i==19)
            self.assertTrue(strategy.allowed(records,strategy.SYMBOLS[turn],'Kısa',now))
            best=max(pool.values(),key=lambda x:selection.order(x,records,now))
            self.assertEqual(best['score'],90)
            records.append(dict(best,start=now,result='TP'))
        self.assertFalse(strategy.allowed(records,'EURGBP','Kısa',now+1800))
    def test_tie(self):
        a=dict(symbol='EURUSD',term='Kısa',cost_r=.12,score=75)
        b=dict(a,cost_r=.05)
        self.assertGreater(selection.order(b,[],1),selection.order(a,[],1))
    def test_conditional_never_sent(self):
        self.assertFalse(selection.allowed_model(dict(baseline=False)))
        self.assertFalse(selection.allowed_model(dict(baseline=True,entry_mode='Geri çekilme bekle')))
    def test_retest(self):
        r=dict(regime='Trend dönüş testi',baseline=False,strong=True,room=True,aligned=12,body=.7,sign=1,
               flags=dict.fromkeys(('EMA','DI','ADX','Supertrend','ATR'),True),axes={'M5':1},confirm_tf='M5')
        self.assertTrue(selection.allowed_model(r))
        r['aligned']=6
        self.assertFalse(selection.allowed_model(r))
    def test_unique(self):
        for s in strategy.SYMBOLS:
            for t in strategy.TERMS:
                if t=='Kısa':continue
                views=selection.scans(s,['Kısa',t])
                self.assertEqual(len({tf for term,tf in views}),len(views))
                self.assertEqual(views[-1][0],t)

    def test_pipeline(self):
        now=datetime(2026,12,29,10,tzinfo=timezone.utc).timestamp()
        _,src=sample()
        def rows(step):
            return [[now-(len(src)-i)*step,*[p/3000 for p in x[1:5]],x[5]] for i,x in enumerate(src)]
        bars=rows(900)
        p=bars[-1][4]
        def yahoo(s,tf):return now,p,rows(market.SECONDS[tf])
        for size,clear in ((1,False),(5,False),(1,True)):
            db=dict(records=[],samples={},providers={})
            def quote(s):
                if s in ['EURUSD','GBPUSD','AUDUSD','NZDUSD','USDCHF'][:size]:
                    db['providers'][s]='Test'
                    return now,p,bars
            with ExitStack() as st:
                for k,val in [('db',db),('live',False)]:st.enter_context(patch.object(radar,k,val,create=True))
                for obj,key,val in [(radar.time,'time',now),(market,'reference',{}),(radar.events,'refresh',{}),
                    (feeds_v5,'warm',None),(feeds_v5,'drivers',{'DXY':1,'ABD 10Y':1}),
                    (radar.news,'scan',[(now-4000,'a','test','https://example.org'),(now-3800,'b','other','https://example.net')]),
                    (v6,'trends',dict.fromkeys(v6.FRAMES,1))]:
                    st.enter_context(patch.object(obj,key,return_value=val))
                st.enter_context(patch.object(market,'yahoo',side_effect=yahoo))
                st.enter_context(patch.object(radar,'fetch',side_effect=quote))
                if clear:
                    st.enter_context(patch.object(radar.evaluation,'evaluate',return_value=dict(blocked=[],score=85)))
                    st.enter_context(patch.object(selection,'allowed_model',return_value=True))
                    refresh=st.enter_context(patch.object(radar,'refresh_entry',return_value='test_eski_fiyat'))
                post=st.enter_context(patch.object(radar,'send'))
                st.enter_context(patch('builtins.print'))
                radar.run()
                if clear:
                    refresh.assert_called_once()
                    self.assertEqual(db["health"]["rejections"]["test_eski_fiyat"],1)
                self.assertEqual(post.call_count,0,db["health"])
                self.assertEqual(db["health"]["selection"]["unique"],size)
                self.assertTrue(db['health']['selection']['shortage'])
                self.assertEqual(db['health']['selection']['plans'],size*5)

    def test_private_report(self):
        import panel6
        db=dict(heartbeat=1798541000,records=[],health=dict(selection={'daily':4,'plans':29},rejections={'<x>':1},fresh=10,news=3,pending=0,lag_seconds=20))
        report=panel6.report(db)
        self.assertIn('4 / 23',report)
        self.assertNotIn('<x>',report)
        self.assertIn('Farklı plan',report)
    def test_daily_reconstruction(self):
        import recovery
        now=86400*110
        b=[[i*3600,1,2,1,2,0] for i in range(24*110)]
        with patch.object(market,'closed_bars',return_value=[[0,1,0,1,2,0]]*150),patch.object(market,'_chart',side_effect=[OSError(),(now,2,b)]):
            bars=recovery.candles('EURUSD','D1',now,{}, {})
        self.assertEqual(len(bars),110)
        self.assertEqual(bars[-1][0],now-86400)
