from unittest import TestCase
import publish,events,radar,strategy
from test_radar import sample
class Format(TestCase):
    def test_stars_and_text(self):
        r,b=sample()
        r.update(symbol='XAUUSD',entry=3608,support=3604.5,resistance=3615,news='unrelated',version=6)
        for score,n in [(70,1),(79,1),(80,2),(89,2),(90,3),(100,3)]:
            text=publish.caption(dict(r,score=score))
            self.assertEqual(text.count('⭐'),n)
            self.assertIn('3.608,00',text)
            self.assertIn('📊 Teknik Analiz',text)
            for k in ('V6','unrelated','lot','olasılık','Masraflar','Yalnız TP'):self.assertNotIn(k,text)
            self.assertTrue(text.endswith('🔻 Destek: 3.604,50\n🔺 Direnç: 3.615,00\n\nYatırım tavsiyesi değildir.'))
    def test_news(self):
        sources=[]
        items=[(3,'a','Fed raises rates today','https://a.example/news'),(1,'b','Fed hikes rates','https://b.example/news'),(4,'c','Gold rises','https://c.example/news')]
        d,key,conflict=events.bias('EURUSD',items,5,sources)
        self.assertEqual(d,-1)
        r,_=sample()
        r.update(event=key,source_url=sources[0],symbol='EURUSD',score=94,sign=d,news=items[-1][-1])
        text=publish.caption(r)
        self.assertIn('Fed politika faizini yükseltti.',text)
        self.assertIn('SELL ⬇️',text)
        self.assertNotIn('Teknik Analiz',text)
        self.assertNotIn('c.example',text)
        self.assertIn(sources[0],text)
        self.assertLessEqual(len(text.encode('utf-16-le')),2048)
    def test_market_rotation(self):
        for i in range(10):
            symbols=radar.scan_order(strategy.CORE+strategy.US+strategy.TR_STOCK,i)
            for s in strategy.US+strategy.TR_STOCK+['NASDAQ','DAX']:self.assertEqual(symbols.count(s),1)
    def test_months(self):
        self.assertEqual(publish.horizon({'term':'6 ay','eta':'6 ay'}),'6 aylık')
