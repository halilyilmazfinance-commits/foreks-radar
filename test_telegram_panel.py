import unittest
from unittest.mock import patch
from telegram_panel import Panel

class PanelTest(unittest.TestCase):
    def setUp(self):
        self.db={};self.saves=0
        def save():self.saves+=1
        def api(method,**a):
            if method=="getWebhookInfo":return {"url":""}
            if method=="getChat":return {"id":-1000 if a["chat_id"]=="@primary" else int(a["chat_id"]),"type":"supergroup","title":"Grup"}
            if method=="getMe":return {"id":9000}
            if method=="getChatMember":return {"status":"administrator"}
            if method=="leaveChat":return True
            raise AssertionError(method)
        self.p=Panel(self.db,save,api)
        with patch.dict("os.environ",RADAR_PANEL_OWNER="10001",RADAR_PANEL_ADMINS="10002,10003",RADAR_CHAT="@primary"):self.p.start()
    def member(self,actor,id,status="administrator"):
        self.p.membership({"chat":{"id":id,"title":"Grup","type":"supergroup"},"new_chat_member":{"status":status},"from":{"id":actor}})
    def test_roles(self):
        p=self.p
        self.assertTrue(p.owner("10001"));self.assertFalse(p.owner("10002"))
        self.assertIsNone(p.command("12345","/panel"))
        self.assertIn("Yalnız",p.command("10002","/yetkial 10003")["text"])
        p.command("10001","/yetkial 10003");self.assertFalse(p.authorized("10003"))
        p.start();self.assertFalse(p.authorized("10003"))
        self.assertIsNone(p.action("10003","rp:pause"))
        p.command("10001","/yetkiver 10003");self.assertTrue(p.authorized("10003"))
    def test_groups(self):
        p=self.p
        self.member(10002,-1001);self.member(12345,-1002)
        self.assertEqual(p.destinations(),["-1000","-1001"])
        p.action("10002","rp:block:-1001");self.member(10001,-1001)
        self.assertEqual(p.destinations(),["-1000"])
        p.action("10003","rp:allow:-1002");self.assertEqual(p.destinations(),["-1000","-1002"])
        p.action("10002","rp:pause");self.assertEqual(p.destinations(),[])
        p.action("10001","rp:resume");self.assertEqual(p.destinations(),["-1000","-1002"])
        p.action("10003","rp:leave:-1002");self.member(10001,-1002)
        self.assertEqual(p.destinations(),["-1000"])
        p.action("10001","rp:block:-1000");self.assertEqual(p.destinations(),[])
class RouteTest(unittest.TestCase):
    def test_group_delivery_and_tp_parent(self):
        import radar
        from types import SimpleNamespace
        routes=['-1000','-1001','-1002']
        registry=SimpleNamespace(state={'primary':'-1000'},destinations=lambda:routes,call=lambda *a,**k:{'status':'administrator','user':{'is_bot':True}})
        r={'symbol':'XAUUSD','term':'Kısa'}
        with patch.object(radar,'live',True,create=True),patch.object(radar,'db',{},create=True),patch.object(radar,'save'),patch.object(radar,'Panel',return_value=registry),patch.dict('os.environ',RADAR_TOKEN='12345:fixture',RADAR_STAGE='1'),patch.object(radar,'telegram',side_effect=[10,20,RuntimeError('mock failure'),30]) as send:
            radar.send(r,'signal',b'fixture')
            self.assertEqual(r['message_groups'],{'-1000':10,'-1001':20,'-1002':'uncertain'})
            r['result']='TP';routes[:]=['-1001','-1002','-1003']
            radar.send(r,'TP')
            self.assertEqual(r['reply_groups'],{'-1001':30})
            self.assertEqual(send.call_args.args[2],20)
            self.assertEqual(send.call_args.kwargs['target'],'-1001')
            self.assertEqual(send.call_count,4)
            radar.send(r,'TP');self.assertEqual(send.call_count,4)
    def test_paused_and_no_sl_message(self):
        import radar
        from types import SimpleNamespace
        registry=SimpleNamespace(state={'primary':'-1000'},destinations=lambda:[])
        with patch.object(radar,'live',True,create=True),patch.object(radar,'db',{},create=True),patch.object(radar,'save'),patch.object(radar,'Panel',return_value=registry),patch.object(radar,'telegram') as send:
            radar.send({'symbol':'XAUUSD','term':'Kısa'},'signal',b'fixture')
            radar.send({'result':'SL','message':1},'SL')
            send.assert_not_called()
if __name__=="__main__":unittest.main()
