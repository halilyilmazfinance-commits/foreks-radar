"""Spot-only OHLC for XAU and XAG. No futures, interpolation or unfinished bars."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from math import isfinite
import time
import market

METALS=('XAUUSD','XAGUSD')
INTERVALS={'M1':'1m','M5':'5m','M15':'15m','M30':'30m','H1':'1h','H4':'4h','D1':'1d'}
ROOT='https://biquote.io/api/'

def stamp(value):
    dt=datetime.fromisoformat(value.replace('Z','+00:00'))
    if dt.tzinfo is None:raise ValueError('timezone')
    return dt.timestamp()

def tick(s,reference):
    if s not in METALS:raise ValueError('metal')
    data=market.read(ROOT+s)
    t=stamp(data['timestamp'])
    bid,ask=data['bid'],data['ask']
    mid=(bid+ask)/2
    if (data['symbol']!=s or data['stale'] is not False or data['marketState']!='open'
        or not 0<bid<ask<bid*1.005 or not 0<=time.time()-t<=120
        or not 0<=time.time()-reference[0]<=300 or not reference[1]>0
        or not abs(mid/reference[1]-1)<=.003):raise ValueError('spot cross check')
    return t,mid,ask-bid

def parse(data,s,tf,now,price):
    if s not in METALS or data['symbol']!=s or data['interval']!=INTERVALS[tf]:raise ValueError('identity')
    period=market.SECONDS.get(tf,60)
    rows=[]
    for x in data['bars']:
        if x['isOpen'] is not False:continue
        t=stamp(x['openTime'])
        if t+period>now:continue
        o,h,l,c,v=(x[k] for k in ('open','high','low','close','tickVolume'))
        if (t%period or not all(map(isfinite,(o,h,l,c,v))) or v<0
            or not 0<l<=min(o,c)<=max(o,c)<=h):raise ValueError('OHLC')
        rows.append([t,o,h,l,c,v])
    rows.sort()
    if not rows or any(a[0]>=b[0] for a,b in zip(rows,rows[1:])):raise ValueError('timestamps')
    # Require the latest completed interval for intraday scans.
    if now-rows[-1][0]>=2*period or abs(rows[-1][4]/price-1)>(.12 if tf=='D1' else .05):
        raise ValueError('age or price')
    return rows

def refresh(db,quotes):
    active=[s for s in METALS if s in quotes]
    data=db.setdefault('metal_frames',{})
    def load(job):
        s,tf=job
        try:
            payload=market.read(ROOT+s+'/ohlc?interval='+INTERVALS[tf]+'&limit=200')
            return parse(payload,s,tf,time.time(),quotes[s][1])
        except Exception as exc:
            print('Metal veri hatası',s,tf,type(exc).__name__)
            return []
    jobs=[(s,tf) for tf in INTERVALS for s in active]
    with ThreadPoolExecutor(4) as pool:
        for (s,tf),rows in zip(jobs,pool.map(load,jobs)):
            if not rows:continue
            frames=data.setdefault(s,{})
            if tf=='M1':
                by_time={x[0]:x for x in frames.get(tf,[])+rows}
                rows=sorted(by_time.values())[-1800:]
            frames[tf]=rows
    for s in active:
        sizes={tf:len(closed(db,s,tf,time.time(),quotes[s][1])) for tf in INTERVALS}
        print('Doğrulanmış spot mumlar',s,sizes,flush=True)

def closed(db,s,tf,now,price=None):
    rows=db.get('metal_frames',{}).get(s,{}).get(tf,[])
    period=market.SECONDS.get(tf,60)
    if not rows or not period<=now-rows[-1][0]<2*period:
        if tf not in ('M5','M15','M30','H1','H4'):return []
        from recovery import resample
        frames=db.get('metal_frames',{}).get(s,{})
        for lower,step in [('H1',3600),('M30',1800),('M15',900),('M5',300),('M1',60)]:
            if step>=period or not frames.get(lower):continue
            rebuilt=resample(frames[lower],step,period,now)
            if len(rebuilt)>=100 and period<=now-rebuilt[-1][0]<2*period:
                rows=rebuilt[-150:]
                break
        else:return []
    if price is not None and abs(rows[-1][4]/price-1)>(.12 if tf=='D1' else .05):return []
    return rows

def cost(db,s,q,default):
    detail=db.get('metal_ticks',{}).get(s)
    if not detail or detail[0]!=q[0] or detail[1]!=q[1] or not 0<=time.time()-detail[0]<=120:
        return default
    # Full observed spread plus one reference price step per side.
    return round(detail[2]+(0.002 if s=='XAGUSD' else 0.02),8)
