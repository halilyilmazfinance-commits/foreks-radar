"""One independent scan per invocation, with encrypted persistent state."""
import os, time, json, hashlib, base64, sys, subprocess
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from cryptography.fernet import Fernet
from strategy import SYMBOLS, TERMS, allowed, priority, analyse, levels, deadline
from publish import telegram,mirror,caption,WARNING
from chart import draw
import market, news

def storage():
    key=os.environ['RADAR_TOKEN'].encode()
    return Fernet(base64.urlsafe_b64encode(hashlib.sha256(b'foreks-radar-v2:'+key).digest()))

def save():
    if not live:return
    tmp=state.with_suffix('.tmp')
    tmp.write_bytes(storage().encrypt(json.dumps(db).encode()))
    tmp.replace(state)
    if os.getenv('GITHUB_ACTIONS')=='true':
        for args in (['add','radar.enc'],['commit','-qm','Radar checkpoint'],['push','origin','HEAD:main']):
            subprocess.run(['git',*args],check=True,timeout=40)

def send(r,text,image=None):
    if image is None and r.get('result')!='TP':return
    if not live:
        print('Önizleme',r['symbol'],r['term'])
        return
    field='message' if image else 'reply'
    r[field]='pending'
    save()
    try:
        r[field]=telegram(text,image,None if image else r['message'])
    except Exception as exc:
        print('Teslim doğrulanamadı',type(exc).__name__)
        raise SystemExit(1)
    if os.getenv('RADAR_STAGE')=='2' and (image or r.get('x_message')):
        try:r['x_'+field]=mirror(text,image,r.get('x_message'))
        except Exception:r['x_error']=field
    save()

def candidate(s,term,headline,now,quotes,rates):
    tf=market.frame(s,term)
    period=market.SECONDS[tf]
    bars=market.closed_bars(s,tf,now,quotes,db.get('hourly'))
    if not bars or now-bars[-1][0]>period*2.2:return
    a=analyse(bars)
    if not a:return
    t,p,_=quotes[s]
    unit,digits,fx=market.contract(s,p,rates)
    p=round(p,digits)
    plan=levels(p,0,a,10**-digits,digits,lambda v:(v-p)*a['sign']*unit*fx)
    if not plan:return
    ratio=abs(plan['tp']-p)/a['atr']
    eta=term if term in ('3 ay','6 ay') else {
        'Kısa':('1–6 saat','6–12 saat'),'Orta':('1–3 gün','3–5 gün'),
        'Uzun':('1–2 hafta','2–4 hafta')}[term][ratio>2.5]
    ref='Gold API (örneklenmiş)' if s in market.SPOT else 'Yahoo Finance '+market.source(s)
    return dict(**plan,**a,symbol=s,term=term,eta=eta,news=headline,unit=unit,fx=fx,
                ref=ref,tf=tf,quote=t,start=now,end=deadline(term,now),cursor=now),bars

def outcome(r,rows,now,period=60):
    # Discard overlapping first minute for TP. A possible early stop invalidates the scenario.
    for t,o,h,l,c,v in rows:
        if t+period<=r['cursor'] or t>min(now,r['end']):continue
        if t+period>now:break
        up=r['sign']==1
        stop=l<=r['sl'] if up else h>=r['sl']
        target=h>=r['tp'] if up else l<=r['tp']
        partial=t<r['start'] or t+period>r['end']
        if stop and (target or partial):return 'Belirsiz'
        if stop:return 'SL'
        if target and not partial:
            r['hit']=t
            return 'TP'
        r['cursor']=t+period if period else t+.001
    if now>=r['end']:return 'Süre doldu'

def follow(r,now,quotes):
    if r.get('result') or r.get('message')=='pending':return
    s=r['symbol']
    if s in market.SPOT:
        rows=quotes[s][2] if s in quotes else []
        period=0
    else:
        _,_,rows=market.yahoo(s,'M1')
        period=60
    if now-r['cursor']>4*86400:
        status='Belirsiz'
    else:
        status=outcome(r,rows,now,period)
    if not status:return
    r['result']=status
    if status=='TP':
        note='Örneklenen spot fiyat' if not period else '1 dakikalık referans mum'
        send(r,f"{s} · {'BUY ⬆️' if r['sign']==1 else 'SELL ⬇️'} · TP {r['tp']} görüldü.\n{note} · 1 örnek lot brüt {r['gain']:+.2f} USD"
             f" (giriş kuru).\nMasraflar hariç. Yalnız TP sonuçları paylaşılır.\n"+WARNING)

def fetch(s):
    try:
        return market.spot(s,db['samples']) if s in market.SPOT else market.yahoo(s,'M15')
    except Exception as e:
        print(s,type(e).__name__)
        return None

def check_target():
    import urllib.request,urllib.parse
    token=os.environ['RADAR_TOKEN']
    chat=os.environ['RADAR_CHAT']
    try:
        payload=urllib.parse.urlencode({'chat_id':chat,'user_id':int(token.split(':')[0])}).encode()
        with urllib.request.urlopen('https://api.telegram.org/bot'+token+'/getChatMember',payload,timeout=15) as res:
            member=json.load(res)['result']
        if member['status']!='administrator' or not member['user']['is_bot']:
            raise ValueError()
    except Exception:
        raise SystemExit('Telegram yönetici yetkisi doğrulanamadı.') from None
    print('Telegram yönetici erişimi doğrulandı.')

def run():
    if live:check_target()
    records=db['records']
    now=time.time()
    if any('pending' in (r.get('message'),r.get('reply')) for r in records):
        raise SystemExit('Önceki teslim belirsiz. Çift yayın engellendi.')
    # Rotate markets and timeframes to keep provider traffic low.
    cycle=db.get('cycle',0)
    db['cycle']=cycle+1
    group=list(dict.fromkeys(list(market.SPOT)+['EURUSD','WTI','USDJPY','USDTRY','GBPUSD']+
                              SYMBOLS[4+cycle%5::5]))
    with ThreadPoolExecutor(5) as pool:
        results=dict(zip(group,pool.map(fetch,group)))
    now=time.time()
    quotes={s:q for s,q in results.items() if q and 0<=now-q[0]<=300 and q[1]>0}
    market.archive(db['samples'],db.setdefault('hourly',{}))
    daily=market.reference()
    quotes={s:q for s,q in quotes.items() if market.sane(s,q[1],daily)}
    rates={s:q[1] for s,q in quotes.items()}
    for r in records:
        try:follow(r,now,quotes)
        except (KeyError,ValueError,OSError) as e:print('Takip',type(e).__name__)
    items=news.scan(cycle)
    active=sorted(set(i[1] for i in items))
    # Keep headlines from rotating feeds until next fetch, never past the freshness window.
    cached=[tuple(i) for i in db.get('brief',[]) if 0<=time.time()-i[0]<5400]
    db['brief']=items=sorted({i[3]:i for i in cached+items}.values(),reverse=True)[:350]

    now=time.time()
    quotes={s:q for s,q in quotes.items() if 0<=now-q[0]<=300}
    print('Güncel fiyat sayısı',len(quotes),'Haber kaynakları',active,flush=True)
    best=None
    for s in quotes:
        headline=news.context(s,items,now)
        if headline is None:continue
        terms=['Kısa',('Orta','Uzun','3 ay','6 ay')[cycle%4]]
        for term in terms:
            if not allowed(records,s,term,now):continue
            try:pair=candidate(s,term,headline,now,quotes,rates)
            except Exception as e:
                print('Veri',s,type(e).__name__)
                continue
            if not pair:continue
            r,bars=pair
            score=r['score']+priority(s,records,now)+(3 if term=='Kısa' else 0)
            if not best or score>best[0]:best=score,r,bars
    if best:
        _,r,bars=best
        q=fetch(r['symbol'])
        if q and 0<=time.time()-q[0]<=300 and abs(q[1]-r['entry'])<=.1*r['atr']:
            r['start']=r['cursor']=time.time()
            r['end']=deadline(r['term'],r['start'])
            pic=draw(r,bars)
            records.append(r)
            send(r,caption(r),pic)
    db['records']=[r for r in records if not r.get('result') or now-r['start']<200*86400]
    print('Tarama bitti. Açık senaryo sayısı',sum(not r.get('result') for r in records))
    save()

if __name__=='__main__':
    from dotenv import load_dotenv
    load_dotenv('radar.env')
    live='--live' in sys.argv
    state=Path('radar.enc')
    if live and not all(os.getenv(k) for k in ('RADAR_TOKEN','RADAR_CHAT')):
        raise SystemExit('Telegram ayarları eksik.')
    db=json.loads(storage().decrypt(state.read_bytes())) if live and state.exists() else {'records':[],'samples':{}}
    run()
