"""Closed-candle features and transparent, non-probabilistic scoring."""
from statistics import mean,median,correlation
from math import isfinite
from strategy import ema,analyse,TR,US,TR_STOCK
from datetime import datetime
import quality

WEIGHTS=dict(trend=15,mtf=15,zone=10,liquidity=10,momentum=10,news=15,rr=10,volume=5,volatility=5,session=5)

def grade(n):
    return 'Elite' if n>=90 else 'Güçlü' if n>=80 else 'Standart' if n>=70 else 'Ele'

def directional(b):
    # Wilder smoothing and trailing Supertrend bands
    tr=plus=minus=adx=0
    upper=lower=None
    side=1
    for i,(a,x) in enumerate(zip(b,b[1:]),1):
        u,v=x[2]-a[2],a[3]-x[3]
        n=min(i,14)
        tr+=(max(x[2],a[4])-min(x[3],a[4])-tr)/n
        plus+=((u if u>max(v,0) else 0)-plus)/n
        minus+=((v if v>max(u,0) else 0)-minus)/n
        if i<14:continue
        dx=100*abs(plus-minus)/(plus+minus or 1)
        adx+=(dx-adx)/min(i-13,14)
        m=(x[2]+x[3])/2
        hi,lo=m+3*tr,m-3*tr
        upper=hi if upper is None or a[4]>upper else min(upper,hi)
        lower=lo if lower is None or a[4]<lower else max(lower,lo)
        if x[4]>upper:side=1
        elif x[4]<lower:side=-1
    return adx,100*plus/(tr or 1),100*minus/(tr or 1),side

def rsi(c):
    delta=[x-y for x,y in zip(c[-14:],c[-15:-1])]
    return 100*sum(max(v,0) for v in delta)/(sum(map(abs,delta)) or 1)

def features(b):
    if len(b)<100 or any(not all(map(isfinite,x)) or not 0<x[3]<=min(x[1],x[4])<=max(x[1],x[4])<=x[2] or x[5]<0 for x in b):return
    if any(x[0]>=y[0] for x,y in zip(b,b[1:])):return
    c=[x[4] for x in b]
    _,o,h,l,p,v=b[-1]
    spans=[max(x[2],y)-min(x[3],y) for x,y in zip(b[-60:],c[-61:-1])]
    atr=mean(spans[-14:])
    if not atr or not median(spans) or h==l or spans[-1]>2.6*atr:return
    prev=b[-21:-1]
    lo=min(x[3] for x in prev)
    hi=max(x[2] for x in prev)
    if hi<=lo:return
    a=analyse(b)
    adx,plus,minus,st=directional(b)
    fast,slow=ema(c,20),ema(c,50)
    sweep=(l<lo<p and p>o) or (h>hi>p and p<o)
    if a:
        d=a['sign']
        regime='Momentum' if abs(p-o)>.9*atr else 'Kırılım' if adx<25 else 'Trend'
    elif sweep and lo<p<hi and not (l<lo and h>hi):
        d=1 if l<lo else -1
        regime='Likidite avı' if abs(p-o)>.35*atr else 'Sahte kırılım'
    elif adx<20 and lo<p<hi and min(p-lo,hi-p)<.6*atr and (p-o)*(hi+lo-2*p)>0:
        d=1 if p>o else -1
        regime='Yatay'
    elif adx>=25 and (fast[-1]-slow[-1])*(p-o)>0 and l<fast[-1]<h and abs(p-fast[-1])<atr:
        d=1 if p>o else -1
        regime='Trend dönüş testi'
    else:return
    level=a['level'] if a else fast[-1] if regime=='Trend dönüş testi' else lo if d>0 else hi
    volbase=median(x[5] for x in prev)
    vol=v/volbase if volbase else None
    total=sum(x[5] for x in b[-20:])
    vw=sum(sum(x[2:5])*x[5]/3 for x in b[-20:])/total if total else None
    coarse=c[-100:][3::4]
    f,g=ema(coarse,6),ema(coarse,16)
    idx=3 if d>0 else 2
    opp=5-idx
    j=max(range(len(b)-30,len(b)-6),key=lambda i:-d*b[i][idx])
    ob=next((x for x,y in reversed(list(zip(b[-16:-1],b[-15:]))) if d*(x[4]-x[1])<0 and d*(y[4]-x[opp])>.25*atr),None)
    flags=dict(EMA=d*(fast[-1]-slow[-1])>0, slope=d*(slow[-1]-slow[-6])>0,
        MTF=d*(f[-1]-g[-1])>0, coarseSlope=d*(g[-1]-g[-4])>0,
        ADX=adx>=23, DI=d*(plus-minus)>0, Supertrend=st==d,
        VWAP=None if vw is None else d*(p-vw)>0,volume=None if vol is None else vol>=1.1,
        RSIdiv=d*(b[-1][idx]-b[j][idx])<0 and d*(rsi(c)-rsi(c[:j+1]))>0,
        FVG=any(d*(x[idx]-y[opp])>0 and d*(p-y[opp])>0 for x,y in zip(b[-5:],b[-7:-2])),
        OB=bool(ob and 0<d*(p-ob[idx])<3*atr),
        Fibonacci=any(abs(p-(lo+k*(hi-lo)))<.25*atr for k in (.382,.5,.618)),
        sweep=sweep, BOS=bool(a and d*(fast[-2]-slow[-2])>0),
        CHoCH=d*(p-(max(x[2] for x in b[-6:-1]) if d>0 else min(x[3] for x in b[-6:-1])))>0 and d*(fast[-6]-slow[-6])<0,
        engulf=d*(b[-2][4]-b[-2][1])<0 and d*(p-b[-2][1])>=0 and d*(o-b[-2][4])<=0,
        pin=abs(b[-1][idx]-(min(o,p) if d>0 else max(o,p)))>.55*(h-l),
        zone=min(abs(p-lo),abs(p-hi))<=.5*atr,ATR=.65<=atr/median(spans)<=1.8)
    return dict(sign=d,level=level,rsi=rsi(c),atr=atr,vol=vol if vol is not None else 1,
        flags=flags,regime=regime,baseline=bool(a),adx=round(adx,1),support=lo,resistance=hi,
        demand=[lo,lo+.2*atr],supply=[hi-.2*atr,hi],body=d*(p-o)/atr)

def penalty(s,d,quotes,records):
    def returns(k):
        rows=quotes.get(k,(0,0,[]))[2][-61:-1]
        return {(x[0],y[0]):y[4]/x[4]-1 for x,y in zip(rows,rows[1:]) if x[4]>0}
    x=returns(s)
    def usd(k):return int(k.startswith('USD'))-int(k.endswith('USD'))
    risk=0
    for r in records:
        if r.get('result'):continue
        k=r['symbol']
        if usd(k)*usd(s)*d*r['sign']>0:risk=max(risk,3)
        y=returns(k)
        keys=x.keys() & y.keys()
        if len(keys)<20:continue
        try:rho=correlation([x[i] for i in keys],[y[i] for i in keys])*d*r['sign']
        except ValueError:continue
        if rho>.6:risk=max(risk,round(10*rho))
    return risk

def score(r,view,signals,risk,opened):
    f=r['flags']
    rr=abs(r['gain']/r['loss'])
    aligned=sum(x==r['sign'] for x in signals.values())
    opposed=len(signals)-aligned
    points=dict(trend=5*f['EMA']+3*f['slope']+4*f['Supertrend']+3*f['ADX'],
        mtf=r.get('aligned',9*f['MTF']+6*f['coarseSlope']),
        zone=4*f['zone']+3*(f['BOS'] or f['CHoCH'] or f['Fibonacci'])+3*r.get('room',False),
        liquidity=5*(f['sweep'] or f['BOS'])+3*(f['OB'] or f['FVG'])+2*(f['pin'] or f['engulf'] or r['body']>.5),
        momentum=4*f['DI']+3*(r['body']>.35)+3*(f['RSIdiv'] or 53<=50+r['sign']*(r['rsi']-50)<=75),
        news=max(0,min(15,(10 if view==r['sign'] else 0)+min(8,4*aligned)-4*opposed)),
        rr=(max(0,min(10,round(10*(rr-r['cost_r'])/(1+r['cost_r'])))) if r.get('version')==6 else (10 if rr>=1.5 else 8 if rr>=1.2 else 6 if rr>=.98 else 2)),
        volume=3*int(bool(f['volume']))+2*int(bool(f['VWAP'])),volatility=5*int(f['ATR']),session=5*int(opened))
    n=max(0,sum(points.values())-risk)
    r.update(points=points,score=n,grade=grade(n),risk_penalty=risk,drivers=signals,rr=round(rr,2),
        hour=datetime.fromtimestamp(r['start'],TR).hour,topic=r.get('event') or ('Gündem' if r.get('news') else 'Yok'))
    if view:r['regime']='Haber / '+r['regime']
    return n

def report(rows):
    result=quality.breakdown(rows)
    durations=[(x['hit']-x['start'])/60 for x in rows if x.get('result')=='TP' and 'hit' in x]
    result['tp_minutes']=round(mean(durations),1) if durations else None
    for key in ('hour','regime','topic','grade','lab'):
        result[key]={str(v):quality.report([x for x in rows if x.get(key)==v]) for v in {x.get(key) for x in rows}}
    result['features']={k:{str(v):quality.report([x for x in rows if x.get('flags',{}).get(k)==v])
                          for v in (True,False)} for k in {k for x in rows for k in x.get('flags',{})}}
    return result


def variant(r):
    """Paired counterfactual, never passed to the sender."""
    twin=dict(r,shadow=True,lab='ATR karşılaştırması')
    for k in ('message','reply','x_message','x_reply'):twin.pop(k,None)
    mult=1.25 if r['regime'] in ('Yatay','Sahte kırılım') else 1.6
    risk=abs(r['entry']-r['sl'])
    tp=round(r['entry']+r['sign']*risk*mult,r['digits'])
    if tp<=0 or tp==r['entry']:return
    twin.update(tp=tp,gain=abs(tp-r['entry'])*r['unit']*r['fx'],rr=round(abs(tp-r['entry'])/risk,2))
    return twin
