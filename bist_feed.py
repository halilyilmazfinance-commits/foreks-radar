"""BIST only. Physical publication time and exchange data time remain distinct."""
import math,re,time,urllib.request
from datetime import datetime
from email.utils import parsedate_to_datetime
from collections import Counter
from statistics import median
from contextvars import ContextVar
import market,sessions,reserve_feed
from strategy import TR,TR_STOCK

scan=ContextVar('bist_scan',default=None)
class Delayed(tuple):
    pass

def ready(s,q,now):
    if not isinstance(q,Delayed):return sessions.ready(s,q,now)
    return bool(s in TR_STOCK and 900<=now-q[0]<=1200 and sessions.session(s,now)
                and sessions.session(s,q[0])==sessions.session(s,now)
                and math.isfinite(q[1]) and q[1]>0)

def clock(q,now):
    return min(q[0],now-900) if isinstance(q,Delayed) else now

def current(r,now):
    age=now-r['quote']
    return 900<=age<=1200 if r.get('delayed') and r['symbol'] in TR_STOCK else 0<=age<=300

def price(raw):
    return float(raw.replace('.','').replace(',','.'))

def page(url):
    until=market.budget.get()
    left=until-time.monotonic() if until else 7
    if left<.2:raise TimeoutError
    req=urllib.request.Request(url,headers={'User-Agent':'ForeksRadar/1.0'})
    with urllib.request.urlopen(req,timeout=min(7,left)) as r:
        stamp=parsedate_to_datetime(r.headers['Date']).astimezone(TR)
        if not -5<=time.time()-stamp.timestamp()<=180:raise ValueError
        return r.read(3200000).decode('utf8'),stamp

def minute(stamp,hm):
    h,m=map(int,hm.split(':'))
    return stamp.replace(hour=h,minute=m,second=0,microsecond=0).timestamp()

def table(html,stamp):
    out={}
    for row in html.split('</tr>'):
        code=re.search(r'data-name="([A-Z0-9]{3,6}) - ',row)
        val=re.search(r'<td class="text-bold">([\d.,]+)</td>',row)
        hm=re.search(r'<td class="col-price time pl-16">(\d\d:\d\d)</td>',row)
        if code and val and hm:
            try:out[code[1]]=(minute(stamp,hm[1]),price(val[1]),'Döviz.com')
            except ValueError:continue
    return out

def bulk(symbols):
    if not symbols:return {}
    try:return table(*page('https://borsa.doviz.com/hisseler'))
    except Exception as e:
        print('BIST Döviz.com',type(e).__name__)
        return {}

def midas(s):
    if s not in TR_STOCK or not re.fullmatch('[A-Z0-9]{3,6}',s):return
    html,stamp=page('https://www.getmidas.com/canli-borsa/'+s+'-hisse/')
    if '<title>'+s+' ' not in html:return
    v=re.search(r'm26-mchart__value">₺([\d.,]+)<',html)
    hm=re.search(r'Son güncelleme (\d\d:\d\d) GMT\+3',html)
    if v and hm:return minute(stamp,hm[1]),price(v[1]),'Midas'

def observe(s,db):
    if not sessions.session(s,time.time()):return
    ctx=scan.get()
    report=ctx[1] if ctx else {}
    info=report[s]={'status':'kaynak_hatası'}
    best=None
    for host in ('query1','query2'):
        try:
            q=reserve_feed.limited(lambda:market._chart(s,'M15',host),3)
            t,p,rows=q
            if not (math.isfinite(t) and math.isfinite(p) and p>0 and t<=time.time()):continue
            if best is None or t>best[0]:best=q
            if time.time()-t<=1200 and rows:break
        except (OSError,ValueError,TypeError,KeyError,IndexError):continue
    provider='Yahoo '+market.source(s)
    if not best or time.time()-best[0]>1200:
        q=reserve_feed.limited(lambda:market._chart(s,'M15','query1',compact=True))
        if q and reserve_feed.valid(q[0],q[1],1200):
            best=q
        else:
            q,name=reserve_feed.quote(s,age=1200)
            if q:
                best=(*q[:2],best[2] if best else [])
                provider=name
    now=time.time()
    if best and sessions.ready(s,best,now):
        info.update(status='güncel',age=int(now-best[0]))
        db['providers'][s]=provider
        return best
    other=ctx[0].result().get(s) if ctx else None
    def usable(x):
        return x and ready(s,Delayed((x[0],x[1],[])),time.time())
    if not usable(other) and (not ctx or not usable(best)):
        try:other=midas(s)
        except Exception:other=None
    if best and 300<time.time()-best[0]<900:
        info.update(status='beklenmeyen_gecikme')
        return
    if usable(best):
        t,p,rows=best
        if usable(other) and abs(other[0]-t)<=90:
            if abs(other[1]/p-1)>.005:
                info.update(status='fiyat_uyuşmazlığı')
                return
            provider+=' + '+other[2]
    elif usable(other):
        t,p,provider=other
        rows=best[2] if best else []
        if not rows or t-rows[-1][0]>1800:
            try:rows=market.yahoo(s,'M5')[2]
            except Exception:rows=[]
            from recovery import resample
            rows=resample(rows,300,900,t)
    else:
        if best:info.update(status='eski_fiyat',age=int(now-best[0]))
        return
    bars=[b for b in rows if b[0]%900==0 and b[0]+900<=t][-150:]
    if not ready(s,Delayed((t,p,bars)),time.time()):return
    info.update(status='gecikmeli_fiyat',age=int(time.time()-t),asof=t,source=provider)
    db['providers'][s]=provider+' (gecikmeli)'
    return Delayed((t,p,bars))

def summary(symbols,report):
    counts=Counter(report.get(s,{}).get('status','süre') for s in symbols)
    delays=[report[s]['age'] for s in symbols if report.get(s,{}).get('status')=='gecikmeli_fiyat']
    return dict(toplam=len(symbols),durum=dict(counts),gecikme_sn=median(delays) if delays else None,
                teyit=sum(' + ' in x.get('source','') for x in report.values()))

def label(r):
    return f"{int((r['start']-r['quote'])//60)} dk gecikmeli"

def activate(r,rows,until):
    """Only a fully observed post-publication candle can activate a scenario."""
    if r.get('activated'):return
    cursor=r['cursor']
    for t,o,h,l,c,v in rows:
        if t<cursor or t+60>min(until,r['end']):continue
        if not sessions.session(r['symbol'],t):continue
        if t-cursor>=60 and not sessions.reopening(r['symbol'],cursor,t,60):
            pair=sessions.session(r['symbol'],cursor)
            if not (r.get('holding_days') and pair and pair[1]-cursor<60
                    and sessions.next_open(r['symbol'],cursor)==t):return 'Belirsiz'
        if not 0<l<=min(o,c)<=max(o,c)<=h or not math.isfinite(h):return 'Belirsiz'
        cursor=r['cursor']=t+60
        if l<=r['entry']<=h:
            if h>=max(r['tp'],r['sl']) or l<=min(r['tp'],r['sl']):return 'Belirsiz'
            r['activated']=t+60
            if r.get('holding_days'):
                r['end']=sessions.equity_end(r['equity_venue'],r['activated'],r['holding_days'])
            return
    if until>=r['end']:return 'Giriş gerçekleşmedi'
    return 'waiting'

# Indicative references only, not the account's broker or a margin estimate.
# https://simplefx.com/instruments/{code}.TR, TRY, 0.01 tick.
# Use the coarser exchange price grid because tracking uses BIST share prints.
SPEC={s:(1,1,10000) for s in 'THYAO ASELS EREGL SAHOL BIMAS TCELL TUPRS TRALT'.split()}

def tick(cents):
    # Borsa Istanbul 19412, Table 1. Prices and steps in kuruş.
    return next(step for limit,step in [(2000,1),(5000,2),(10000,5),(25000,10),
           (50000,25),(100000,50),(250000,100),(math.inf,250)] if cents<limit)

def size(s,p,d,atr,fx):
    from decimal import Decimal
    from strategy import USD_TARGET
    if s not in TR_STOCK or d not in (-1,1) or not all(math.isfinite(x) and x>0 for x in (p,atr,fx)):return
    entry=round(p*100)
    if abs(entry-p*100)>.1 or entry%tick(entry):return
    multiple,lo,hi=SPEC.get(s,(1,1,None))
    # 1.5 ATR minimum, with modeled round trip cost below the 18% ceiling.
    distance=math.ceil(max(atr*1.5,p*.007)*100)
    if hi:distance=max(distance,math.ceil(USD_TARGET*100/(hi*multiple*fx)))
    while distance<entry:
        if not ((entry+distance)%tick(entry+distance) or (entry-distance)%tick(entry-distance)):break
        distance+=1
    if distance>=entry:return
    per=Decimal(distance)*Decimal(str(fx))*multiple/100
    lots=int(Decimal(USD_TARGET)//per)
    if lots<lo or (hi and lots>hi):return
    gain=float(round(lots*per,8))
    if not 495<=gain<=USD_TARGET:return
    return dict(entry=entry/100,tp=(entry+d*distance)/100,sl=(entry-d*distance)/100,
                gain=gain,loss=-gain,digits=2,unit=lots*multiple,bist_sized=True,
                cfd_lots=lots if hi else None,contract_size=multiple if hi else None)

def verify(r):
    expected=size(r['symbol'],r['entry'],r['sign'],r['atr'],r['fx'])
    return bool(expected and all(r.get(k)==v for k,v in expected.items()))
