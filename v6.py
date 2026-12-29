"""Observation only. No trading credentials, no publication from experiments."""
import time,math,statistics,urllib.request,lzma,struct
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime,timezone
from collections import Counter
import market,feeds_v5,quality,sessions
from strategy import ema,TR

FRAMES=('MN1','W1','D1','H4','H1','M15','M5')
RATIOS=(1.2,1.5,2,2.5)

def direction(bars,tf,now):
    step=market.SECONDS[tf]
    if tf=='MN1':
        boundary=datetime.fromtimestamp(now,timezone.utc).replace(day=1,hour=0,minute=0,second=0,microsecond=0).timestamp()
        data=[x for x in bars if x[0]<boundary]
    else:data=[x for x in bars if x[0]+step<=now]
    if len(data)<50 or now-data[-1][0]>step*3:return None
    if any(a[0]>=b[0] for a,b in zip(data,data[1:])):return None
    c=[x[4] for x in data[-150:]]
    if any(not math.isfinite(x) or x<=0 for x in c):return None
    diff=ema(c,20)[-1]-ema(c,50)[-1]
    return (diff>0)-(diff<0)

def trends(s,quotes,db,now):
    def get(tf):
        try:
            if s in market.SPOT:
                import metalfeed
                direct=metalfeed.closed(db,s,tf,now)
                if direct:return direction(direct,tf,now)
                if tf in ('M5','M15'):
                    bars=db.get('spot_m1',{}).get(s,[])
                    bars=market.aggregate(bars,market.SECONDS[tf])
                else:
                    bars=db.get('hourly',{}).get(s,[])
                    bars=market.calendar_bars(bars,tf) if tf in ('MN1','W1') else market.aggregate(bars,market.SECONDS[tf])
            elif tf=='M15':bars=quotes[s][2]
            else:
                token=market.budget.set(time.monotonic()+5)
                try:bars=market.chart_rows(s,tf)
                finally:market.budget.reset(token)
            return direction(bars,tf,now)
        except (OSError,ValueError,IndexError,KeyError,TypeError):return None
    with ThreadPoolExecutor(4) as pool:return dict(zip(FRAMES,pool.map(get,FRAMES)))

def align(r):
    axes=r['axes']
    d=r['sign']
    r['flags']['MTF']=axes.get('H1')==d
    r['flags']['coarseSlope']=axes.get('H4')==d
    relevant={'Kısa':('M5','M15','H1','H4','D1'),'Orta':('M15','H1','H4','D1','W1')}.get(r['term'],('H1','H4','D1','W1','MN1'))
    r['aligned']=3*sum(axes.get(k)==d for k in relevant)
    confirm={'Kısa':'M5','Orta':'H1','Uzun':'H4','3 ay':'D1','6 ay':'W1'}[r['term']]
    r['confirm_tf']=confirm
    if r['flags']['sweep']:return 'Likidite dönüşü'
    if r['body']>.9 and axes.get(confirm)==d:return 'Momentum'
    if abs(r['entry']-r['level'])<=.2*r['atr']:return 'Kırılım testi'
    if axes.get(confirm)==-d:return 'Geri çekilme bekle'
    return 'Anlık'

def confidence(r,records):
    # Estimate using only previously closed, priced public observations.
    rows=[x for x in records if x.get('net_r') is not None and x.get('closed',math.inf)<r['start'] and x.get('version')==6]
    keys=['symbol','regime','hour','sign','topic']
    cohorts=[[x for x in rows if x.get(k)==r.get(k)] for k in keys]
    cohorts.append([x for x in rows if sum(x.get('flags',{}).get(k)==v for k,v in r['flags'].items() if v is not None)>=15])
    samples=[statistics.mean(x['net_r'] for x in a)*len(a)/(len(a)+30) for a in cohorts if len(a)>=20]
    if len(rows)<100 or len(samples)<4:return None
    return round(50+50*math.tanh(statistics.mean(samples)-max(0,r['cost_r']-.05)))

def variants(r):
    for m in RATIOS:
        a={k:v for k,v in r.items() if k not in ('message','reply','x_message','x_reply')}
        delta=abs(r['entry']-r['sl'])*m
        target=round(r['entry']+r['sign']*delta,r['digits'])
        if target<=0 or target==r['entry']:continue
        a.update(tp=target,rr=m,gain=abs(target-r['entry'])*r['unit']*r['fx'],lab=f'Hedef {m:g}R',shadow=True,paired=True)
        yield a

def watch(db,r,why):
    key=(r['symbol'],r['tf'],r['bar'])
    watches=db.setdefault('watch',[])
    if any((x['symbol'],x['tf'],x['bar'])==key for x in watches):return
    x={k:r[k] for k in ('symbol','tf','bar','entry','sign','tp','sl','start','end','level','atr','digits','fx','unit','cost_r','term','regime','hour','topic','score','grade','version','flags')}
    x.update(reason=why,until=min(x['end'],x['start']+3600),seen=x['start'])
    watches.append(x)

def monitor(db,now,quotes):
    # These entries are observational, never passed to send().
    keep=[]
    for x in db.get('watch',[]):
        if now>x['until']:continue
        keep.append(x)
        q=quotes.get(x['symbol'])
        if not sessions.ready(x['symbol'],q,now) or q[0]<=x['seen']:continue
        t,p,_=q
        x['seen']=t
        d=x['sign']
        if d*(p-x['sl'])<=0 or d*(p-x['tp'])>=0:
            db.setdefault('missed',[]).append(dict(symbol=x['symbol'],t=t,why=x['reason'],
                  observed='Hedef tarafı' if d*(p-x['tp'])>=0 else 'Stop tarafı'))
            del db['missed'][:-500]
            keep.pop()
            continue
        distance=d*(p-x['level'])/x['atr']
        if distance<-.4:keep.pop();continue
        if distance<0:x['swept']=True
        if distance<=.12:x['retested']=True
        if d*(p-x['entry'])<-.2*x['atr']:x['pullback']=True
        if distance<=0:continue
        mode=('Likidite dönüşü' if x.get('swept') else 'Geri çekilme' if x.get('pullback') else
              'Tekrar test' if x.get('retested') and distance>.15 else
              'Momentum' if d*(p-x['entry'])>.35*x['atr'] else None)
        if not mode:continue
        risk=abs(x['entry']-x['sl'])
        entry=round(p,x['digits'])
        tp,sl=round(entry+d*risk,x['digits']),round(entry-d*risk,x['digits'])
        if min(tp,sl)>0:
            db['shadow'].append(dict(x,entry=entry,sl=sl,tp=tp,start=now,cursor=now,
                shadow=True,paired=True,entry_mode=mode,lab='Giriş / '+mode,gain=risk*x['unit']*x['fx']))
        keep.pop()
    db['watch']=keep

def audit(rows,quotes,now,history):
    for x in rows:
        if x.get('result')!='SL' or 'review' not in x:continue
        info=x['review']
        if info.get('later_tp') or now>x['closed']+86400:continue
        s=x['symbol']
        bars=quotes.get(s,(0,0,[]))[2] if s in market.SPOT else history.get(s)
        if not bars and s not in market.SPOT and s not in history:
            history[s]=feeds_v5.attempt(lambda:market.yahoo(s,'M1')[2])
            bars=history[s]
        feedback(x,[z for z in bars or () if z[0]+60<=now],info["stop_time"])
        for t,o,h,l,c,v in bars or ():
            if not info['stop_time']<t<=min(now,x['end']):continue
            if t+60>now and s not in market.SPOT:continue
            if (h>=x['tp'] if x['sign']==1 else l<=x['tp']):
                info['later_tp']=t
                break

def m1(s,cursor,now):
    # Retry an incomplete response via the other Yahoo endpoint. Never bridge an
    # actual missing minute by interpolation.
    result=market.yahoo(s,'M1')[2]
    def hole(data):
        prev=cursor
        for x in data:
            t=x[0]
            if t+60<=prev or t+60>now:continue
            if t>prev and not sessions.reopening(s,prev,t,60):return True
            prev=t+60
        return prev==cursor
    if hole(result):
        second=feeds_v5.attempt(lambda:market._chart(s,'M1','query2')[2])
        if second:
            joined={x[0]:x for x in second}
            for x in result:
                if x[0] in joined and cursor<=x[0]<=now-60 and joined[x[0]][1:5]!=x[1:5]:
                    return result
                joined[x[0]]=x
            result=sorted(joined.values())
    return result

def history(s,now):
    date=datetime.fromtimestamp(now,timezone.utc).replace(day=1,hour=0,minute=0,second=0,microsecond=0)
    url=f'https://datafeed.dukascopy.com/datafeed/{s}/{date.year}/{date.month-1:02}/BID_candles_hour_1.bi5'
    with urllib.request.urlopen(url,timeout=8) as response:body=response.read(100000)
    data=lzma.LZMADecompressor(memlimit=64000000).decompress(body,max_length=24*745)
    out=[]
    for sec,o,c,l,h,v in struct.iter_unpack('>IIIIIf',data):
        t=date.timestamp()+sec
        if v==0:continue
        if sec%3600 or sec>=31*86400 or not 0<l<=min(o,c)<=max(o,c)<=h:raise ValueError()
        if t+3600<=now and v>0 and sessions.session(s,t):out.append([t,o/1000,h/1000,l/1000,c/1000,0])
    return out

def backfill(db,now):
    if now-db.get('hour_attempt_v2',0)<3600:return
    db['hour_attempt_v2']=now
    for s in ('XAUUSD','XAGUSD'):
        hist=db['hourly'].setdefault(s,[])
        if len(hist)>=150 or not db['samples'].get(s):continue
        last=db['samples'][s][-1][4]
        bars=feeds_v5.attempt(lambda:history(s,now)) or []
        if bars and abs(bars[-1][4]/last-1)>.1:bars=[]
        if len(bars)<150:
            month=datetime.fromtimestamp(now,timezone.utc).replace(day=1,hour=0,minute=0,second=0,microsecond=0)
            prior=feeds_v5.attempt(lambda:history(s,month.timestamp()-1)) or []
            if prior and abs(prior[-1][4]/last-1)<=.1:bars=prior+bars
        if not bars:
            print('H1 arşivi alınamadı',s)
            continue
        merged={b[0]:b for b in hist}
        merged.update({b[0]:b for b in bars})
        hist[:]=sorted(merged.values())[-30000:]
        db.setdefault('backfill',{})[s]='Dukascopy H1'
        print('Geçmiş doğrulandı',s,len(hist))

def fmt(r):
    return '  '.join(k+{1:' ↑',-1:' ↓',0:' →',None:' –'}[r['axes'].get(k)] for k in FRAMES)

def spot_history(s,start,now):
    if now-start>5*86400:return []
    out=[]
    for day in range(int(start//86400),int(now//86400)+1):
        if datetime.fromtimestamp(day*86400,timezone.utc).weekday()==5:continue
        out.extend(feeds_v5.daily_minutes(s,day*86400))
    return out

def feedback(r,bars,t):
    review=r['review']
    if not bars:return
    future=[x for x in bars if t<x[0]<=min(r['end'],t+3600)]
    if not future:return
    d=r['sign']
    review['recovery']=any(d*(x[4]-r['entry'])>=0 for x in future)
    review['false_break']=any(d*(x[4]-r['level'])<0 for x in future) if 'level' in r else None
    review['adverse_r']=round(max(d*(r['entry']-x[3 if d>0 else 2]) for x in future)/abs(r['entry']-r['sl']),3)
