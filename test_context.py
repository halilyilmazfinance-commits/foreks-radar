from unittest import TestCase
from unittest.mock import patch
from datetime import date
import os
import context_v5 as c, radar, publish, v5
from test_radar import sample

class Checks(TestCase):
    def test_separate_cache(self):
        db={'macro':{'event':{'t':123}}}
        with patch.object(c,'read',side_effect=OSError):
            self.assertEqual(c.refresh(db,1800000000),{})
        self.assertEqual(db['macro']['event']['t'],123)

    def test_yields(self):
        body='<feed>'+''.join(f'<properties><NEW_DATE>2026-12-{day}</NEW_DATE><TC_10YEAR>{value}</TC_10YEAR></properties>'
                              for day,value in [(23,2),(24,2.03),(30,6)])+'</feed>'
        with patch.object(c,'read',return_value=body):
            self.assertEqual(c.treasury(date(2026,12,28),True)['Reel 10Y']['delta'],3)
            self.assertFalse(c.treasury(date(2026,12,20),True))

    def test_eia(self):
        html="""WCESTUS1w.xls >Release Date: 12/23/2026
        2026-Dec</td>12/11&nbsp;</td><td class='B3'>422,481&amp;</td>
        12/18&nbsp;</td><td class='B3'>423,309&amp;</td></tr>"""
        with patch.object(c,'read',return_value=html.encode()):
            data=c.oil(date(2026,12,29),'WCESTUS1','EIA stok')
            self.assertEqual(c.select('WTI',data)['EIA stok']['delta'],828)
            self.assertFalse(c.select('EURUSD',data))
            self.assertFalse(c.oil(date(2026,12,22),'WCESTUS1','EIA stok'))

    def test_no_replay(self):
        with patch.object(radar,'live',True,create=True),patch.object(radar,'save'),patch.object(radar,'telegram') as post:
            for kw in [dict(message=0),dict(message=1,reply='pending'),dict(message=2,shadow=True),dict(message='pending'),{}]:
                radar.send(dict(result='TP',**kw),'test')
            radar.send(dict(message=9),'test',b'pic')
            post.assert_not_called()

    @patch.dict(os.environ,RADAR_CHAT='-11',RADAR_TOKEN='test')
    def test_wrong_parent(self):
        with patch.object(publish.httpx,'post') as post:
            post.return_value.json.return_value={'ok':True,'result':{'chat':{'id':-11},'message_id':29,'reply_to_message':{'message_id':19}}}
            with self.assertRaises(ValueError):publish.telegram('test',parent=20)
            post.assert_called_once()

    def test_long_caption(self):
        r,b=sample()
        r.update(v5.features(b),version=5,unit=100,ref='Test',tf='H1',event='📊'*1000)
        v5.score(r,0,{},0,True)
        text=publish.caption(r)
        self.assertLessEqual(len(text.encode('utf-16-le')),2048)
        self.assertIn('Destek',text)
        self.assertTrue(text.endswith(publish.WARNING))
