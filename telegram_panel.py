"""Independent Telegram management state, stored inside the encrypted radar checkpoint."""
import os,re,time,json,urllib.parse,urllib.request

def valid_user(x):return bool(re.fullmatch(r"[1-9]\d{4,15}",str(x)))
def valid_chat(x):return bool(re.fullmatch(r"-[1-9]\d{0,15}",str(x)))

def api(method,**args):
    body=json.dumps(args).encode()
    request=urllib.request.Request("https://api.telegram.org/bot"+os.environ["RADAR_TOKEN"]+"/"+method,body,{"Content-Type":"application/json"})
    try:
        with urllib.request.urlopen(request,timeout=12) as f:
            j=json.load(f)
            if j.get("ok"):return j["result"]
    except Exception:pass
    raise RuntimeError("Telegram panel API")

# Initial role checks use Telegram-authenticated numeric senders only.
import hashlib,hmac
from functools import lru_cache
_INITIAL = [('e3af2be08ed013a69930137073070cb5', '38a5b3633bc855f6285fc2eda1cfe246e88ae03dc22885d1685141c910d9568b691d21f513fa192026704cfc6c62f58979089ddb7465778b6538b19e9f4ec096'), ('6eace3ecc5ff05b0d84833956d2fab85', '2ae127c194fa2aed78d40451834e4b17addab6905cc5c1e106aac536070f29b84063663ce1167144696ef3bcdab5e4f40e3a4be9003b58e05a9833207040280c'), ('d5bcf31224dcbf346563d2b14e60f3bb', '9047bd481bb79eb22f2eb38ffa76acc132154673ff8833222ffd6bd88c133f451188b2735c41893f51c1265d6b65af976319eedc14590618c128bb8649cc2807')]
@lru_cache(maxsize=128)
def initial_role(uid):
    if not valid_user(uid):return None
    for i,(salt,digest) in enumerate(_INITIAL):
        if hmac.compare_digest(hashlib.scrypt(uid.encode(),salt=bytes.fromhex(salt),n=16384,r=8,p=1).hex(),digest):
            return 'owner' if i==0 else 'admin'
    return None

class Panel:
    def __init__(self,db,save,call=api):
        self.db=db;self.save=save;self.call=call
    @property
    def state(self):return self.db.get("telegram_panel")
    def start(self):
        if self.state:return
        uid=os.getenv("RADAR_PANEL_OWNER","")
        if not uid and os.getenv("GITHUB_REPOSITORY")=="halilyilmazfinance-commits/krncislm":uid="initial"
        if uid!="initial" and not valid_user(uid):return
        admins=[x.strip() for x in os.getenv("RADAR_PANEL_ADMINS","").split(",") if x.strip()]
        if any(not valid_user(x) for x in admins):return
        if self.call("getWebhookInfo").get("url"):return
        chat=self.call("getChat",chat_id=os.environ["RADAR_CHAT"])
        cid=str(chat["id"])
        if not valid_chat(cid):return
        self.db["telegram_panel"]={"owner":uid,"admins":sorted(set(admins)-{uid}),"primary":cid,"groups":{cid:{"name":str(chat.get("title",cid))[:90],"active":True,"member":True,"blocked":False}},"pause":False,"offset":0,"audit":[]}
        self.save()
    def owner(self,uid):
        return bool(self.state and (initial_role(str(uid))=='owner' if self.state['owner']=='initial' else str(uid)==self.state['owner']))
    def authorized(self,uid):
        s=self.state;uid=str(uid)
        return bool(s and (self.owner(uid) or uid in s['admins'] or (s['owner']=='initial' and uid not in s.get('revoked',[]) and initial_role(uid)=='admin')))
    def audit(self,uid,action,target=""):
        s=self.state;s["audit"].append([int(time.time()),str(uid),action,str(target)])
        s["audit"]=s["audit"][-60:]
    def destinations(self):
        s=self.state
        if not s:return [os.environ["RADAR_CHAT"]]
        if s["pause"]:return []
        return [id for id,g in s["groups"].items() if g["active"] and g["member"] and not g["blocked"]]
    def membership(self,e):
        c=e.get("chat",{});cid=str(c.get("id",""));m=e.get("new_chat_member",{})
        if not valid_chat(cid) or c.get("type") not in ("group","supergroup","channel"):return
        gs=self.state["groups"];old=gs.get(cid)
        member=m.get("status")=="administrator" and (c["type"]!="channel" or m.get("can_post_messages") is True)
        if not old and not member:return
        actor=str(e.get("from",{}).get("id",""))
        gs[cid]={"name":str(c.get("title",cid))[:90],"member":member,"active":old["active"] if old else self.authorized(actor),"blocked":old["blocked"] if old else False}
        self.audit(actor,"Üyelik",cid)
    def page(self,uid,page=0):
        s=self.state;ids=sorted(s["groups"]);page=max(0,min(page,max(0,(len(ids)-1)//6)))
        lines=["🛠 Foreks Radar · Yönetim","Yayın: "+("DURAKLATILDI" if s["pause"] else "AKTİF"),f"Grup/kanal: {len(ids)} · Sayfa {page+1}"]
        buttons=[]
        for cid in ids[page*6:page*6+6]:
            g=s["groups"][cid];active=g["member"] and g["active"] and not g["blocked"]
            lines.append(("🟢 " if active else "🔴 ")+g["name"]+" "+cid)
            buttons.append([{"text":("Engelle: " if active else "Etkinleştir: ")+g["name"][:25],"callback_data":"rp:"+("block" if active else "allow")+":"+cid},{"text":"Ayrıl","callback_data":"rp:ask:"+cid}])
        buttons.extend([[{"text":"Tümünü durdur","callback_data":"rp:pause"},{"text":"Devam et","callback_data":"rp:resume"}],[{"text":"◀","callback_data":"rp:page:"+str(max(0,page-1))},{"text":"Yenile","callback_data":"rp:page:"+str(page)},{"text":"▶","callback_data":"rp:page:"+str(page+1)}]])
        if self.owner(uid):
            if s["owner"]=="initial":lines.append("Başlangıç yöneticileri: 2 / İptal kayıtları: "+str(len(s.get("revoked",[]))))
            lines+=["Yöneticiler: "+", ".join(s["admins"]),"/yetkiver ID · /yetkial ID"]
            buttons.append([{"text":"İşlem geçmişi","callback_data":"rp:audit"}])
        return {"text":"\n".join(lines),"reply_markup":{"inline_keyboard":buttons}}
    def command(self,uid,text):
        if not self.authorized(uid):return
        parts=str(text or "").split()
        if not parts:return
        cmd=parts[0]
        if cmd in ("/panel","/start","/gruplar","/durum"):return self.page(uid)
        if cmd in ("/yetkiver","/yetkial"):
            if not self.owner(uid):return {"text":"Yalnız sistem sahibi yetkilidir."}
            if len(parts)!=2 or not valid_user(parts[1]) or self.owner(parts[1]):return {"text":"Geçerli yönetici ID'si girin."}
            if self.state["owner"]=="initial":
                revoked=set(self.state.get("revoked",[]))
                if cmd=="/yetkial":revoked.add(parts[1])
                else:revoked.discard(parts[1])
                self.state["revoked"]=sorted(revoked)
            ids=set(self.state["admins"]);ids.discard(parts[1])
            if cmd=="/yetkiver":ids.add(parts[1])
            self.state["admins"]=sorted(ids);self.audit(uid,cmd,parts[1]);self.save()
            return self.page(uid)
    def action(self,uid,data):
        if not self.authorized(uid):return
        parts=str(data).split(":");s=self.state
        if len(parts)<2 or parts[0]!="rp":return
        cmd=parts[1];arg=parts[2] if len(parts)==3 else ""
        if cmd=="page":return self.page(uid,int(arg) if arg.isdecimal() else 0)
        if cmd=="audit" and self.owner(uid):return {"text":"\n".join(" · ".join(map(str,x)) for x in s["audit"][-12:]) or "Kayıt yok"}
        if cmd in ("pause","resume"):
            s["pause"]=cmd=="pause";self.audit(uid,cmd);self.save();return self.page(uid)
        g=s["groups"].get(arg)
        if not g or not valid_chat(arg):return
        if cmd=="ask":return {"text":"Bu gruptan ayrılsın mı? "+g["name"],"reply_markup":{"inline_keyboard":[[{"text":"Evet","callback_data":"rp:leave:"+arg},{"text":"Vazgeç","callback_data":"rp:page:0"}]]}}
        if cmd=="allow":
            me=self.call("getMe");chat=self.call("getChat",chat_id=arg);m=self.call("getChatMember",chat_id=arg,user_id=me["id"])
            if str(chat["id"])!=arg or m.get("status")!="administrator" or chat["type"]=="channel" and not m.get("can_post_messages"):return {"text":"Yayın yetkisi yok."}
            g.update(active=True,member=True,blocked=False)
        elif cmd in ("block","leave"):
            g["blocked"]=True
            if cmd=="leave":g["member"]=False
        else:return
        self.audit(uid,cmd,arg);self.save()
        if cmd=="leave":
            try:self.call("leaveChat",chat_id=arg)
            except Exception:return {"text":"Yayın engellendi; ayrılma doğrulanamadı."}
        return self.page(uid)
    def poll(self):
        self.start()
        if not self.state:return
        s=self.state
        updates=self.call("getUpdates",offset=s["offset"],limit=20,timeout=0,allowed_updates=["message","callback_query","my_chat_member"])
        for u in updates:
            if u["update_id"]<s["offset"]:continue
            if "my_chat_member" in u:self.membership(u["my_chat_member"])
            m=u.get("message",{});c=u.get("callback_query",{})
            source=c.get("from",{}) if c else m.get("from",{})
            chat=c.get("message",{}).get("chat",{}) if c else m.get("chat",{})
            uid=str(source.get("id",""));answer=None
            if chat.get("type")=="private" and str(chat.get("id"))==uid and self.authorized(uid):
                try:
                    if c:
                        try:self.call("answerCallbackQuery",callback_query_id=c["id"])
                        except Exception:pass
                        answer=self.action(uid,c.get("data"))
                    elif m:answer=self.command(uid,m.get("text"))
                except Exception:answer={"text":"İşlem doğrulanamadı. /panel ile kontrol edin."}
            s["offset"]=u["update_id"]+1;self.save()
            if answer:
                try:self.call("sendMessage",chat_id=uid,**answer)
                except Exception:pass
