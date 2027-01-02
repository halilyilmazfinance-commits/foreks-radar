"""Deterministic challenger. No changes to published scores before validation."""
from collections import defaultdict,Counter
from statistics import median,mean
from math import sqrt,isfinite
import quality,market
from strategy import day,TR
from datetime import datetime

WEIGHTS=dict(trend=15,alignment=15,structure=12,liquidity=10,momentum=10,volume=8,context=8,reach=10,cost=5,history=7)

def ranges(rows,now):
    days=[x for x in rows if x[0]+86400<=now and 0<x[3]<=min(x[1],x[4])<=max(x[1],x[4])<=x[2]]
    if len(days)<21 or now-days[-1][0]>6*86400:return {}
    tr=[max(x[2],p[4])-min(x[3],p[4]) for p,x in zip(days,days[1:])]
    return {str(n):round(median(tr[-n:]),9) for n in (20,60,120) if len(tr)>=n}

def evaluate(r,b,vol,history):
    f=r['flags']
    risk=abs(r['entry']-r['sl'])
    atr=r['atr']
    d=r['sign']
    distance=risk/atr
    days={'Kısa':1,'Orta':5,'Uzun':20,'3 ay':63,'6 ay':126}[r['term']]
    typical=median(vol.values()) if vol else None
    span=typical*sqrt(days) if typical else None
    blockers=[]
    if span and risk>2*span:blockers.append('vade_mesafesi')
    if distance<.35:blockers.append('dar_stop')
    if d*(r['entry']-r['level'])>atr:blockers.append('geç_giriş')
    if r.get('vol',1)<.65 and any(x[5] for x in b[-20:]):blockers.append('zayıf_hacim')
    if d*(r['rsi']-50)>32 and r.get('body',0)>1:blockers.append('aşırı_hareket')
    if r.get('entry_mode')=='Geri çekilme bekle':blockers.append('ters_teyit')
    if r.get('cost_r',1)>.18:blockers.append('maliyet')
    # Require repeated, separated touches of the same pivot for a hard barrier.
    j=2 if d==1 else 3
    levels=[(i,x[j]) for i,x in enumerate(b[-80:-2],len(b)-80)
            if i>=2 and 0<d*(x[j]-r['entry'])<risk*.75
            and d*x[j]==max(d*y[j] for y in b[i-2:i+3])]
    if any(i-k>4 and abs(p-q)<atr*.15 for i,p in levels for k,q in levels):
        blockers.append('güçlü_bariyer')
    past=[a['net_r'] for a in history if a.get('closed',float('inf'))<r['start'] and a.get('net_r') is not None
          and a['symbol']==r['symbol'] and a.get('regime')==r['regime'] and a.get('sign')==d and not a.get('paired')]
    prior=max(0,min(7,round(3.5+4*mean(past)*len(past)/(len(past)+30)))) if len(past)>=30 else 0
    points=dict(trend=5*f['EMA']+3*f['slope']+4*f['Supertrend']+3*f['ADX'],
        alignment=r.get('aligned',0),structure=4*f['zone']+4*bool(f['BOS'] or f['CHoCH'] or f['Fibonacci'])+4*bool(r.get('room')),
        liquidity=5*bool(f['sweep'] or f['BOS'])+3*bool(f['OB'] or f['FVG'])+2*bool(f['pin'] or f['engulf'] or r['body']>.5),
        momentum=4*f['DI']+3*(r['body']>.35)+3*bool(f['RSIdiv'] or 53<=50+d*(r['rsi']-50)<=75),
        volume=5*bool(f['volume'])+3*bool(f['VWAP']),
        context=max(0,min(8,4*bool(r.get('event'))+2*sum(d*x for x in r.get('drivers',{}).values()))),
        reach=(6 if span and risk<=span else 3 if span and risk<=2*span else 0)+2*bool(f['ATR'])+2*(not levels),
        cost=max(0,round(5*(1-r['cost_r']/.18))),history=prior)
    points={k:int(max(0,min(WEIGHTS[k],v))) for k,v in points.items()}
    return dict(points=points,score=sum(points.values()),blocked=blockers,ranges=vol,
                risk_atr=round(distance,3),similar=len(past),similar_net=round(mean(past),4) if past else None)

def distinct(plans):
    best={}
    for x in plans.values():
        if x.get('status')!='puanlandı' or x.get('score') is None:continue
        s=x['symbol']
        if s not in best or best[s]['score']<x['score']:best[s]=x
    return sorted(best.values(),key=lambda x:-x['score'])

def finalists(ranked,lists=None):
    seen=set()
    ordered=sorted(ranked,key=lambda x:x[0],reverse=True)
    if lists is not None:
        from allocation import prioritize
        ordered=prioritize(ordered,lists)
    for item in ordered:
        s=item[1]['symbol']
        if s not in seen:
            seen.add(s)
            yield item
        if len(seen)==20:break

def metrics(rows):
    result=quality.report(rows)
    known=sorted([x for x in rows if x.get('net_r') is not None],key=lambda r:r['closed'])
    streak=worst=0
    for x in known:
        streak=streak+1 if x['net_r']<0 else 0
        worst=max(worst,streak)
    result.update(loss_run=worst,net_usd=round(sum(x['net_r']*abs(x['loss']) for x in known),2) if known else None,
                  cost_usd=round(sum(x['cost_r']*abs(x['loss']) for x in known),2) if known else None)
    return result

def duplicate_exposure(records,s,sign,quotes):
    # One extra same-direction equity slot only for low observed 15m correlation.
    from statistics import correlation,StatisticsError
    def changes(k):
        data=quotes.get(k,(0,0,[]))
        b=[x for x in data[2] if x[0]+900<=data[0]][-100:]
        return {x[0]:x[4]/p[4]-1 for p,x in zip(b,b[1:]) if x[0]-p[0]==900 and p[4]>0}
    same=[x for x in records if not x.get('result') and x['sign']==sign and quality.bucket(x['symbol'])==quality.bucket(s)]
    if len(same)!=1 or s==same[0]['symbol']:return True
    a,b=changes(s),changes(same[0]['symbol'])
    keys=sorted(a.keys()&b.keys())
    if len(keys)<50:return True
    try:return not abs(correlation([a[k] for k in keys],[b[k] for k in keys]))<.4
    except StatisticsError:return True

def continuation(s,b,quote,rates,now):
    """Independent, closed M15 trend-following setup at the current price, research only."""
    import strategy
    if len(b)<100 or not 900<=now-b[-1][0]<1800:return
    if any(not all(map(isfinite,x)) or not 0<x[3]<=min(x[1],x[4])<=max(x[1],x[4])<=x[2] or x[5]<0 for x in b):return
    if any(x[0]>=y[0] for x,y in zip(b,b[1:])):return
    c=[x[4] for x in b]
    ema=strategy.ema(c,20)
    slow=strategy.ema(c,50)
    d=1 if ema[-1]>slow[-1] else -1
    if min(d*(ema[-1]-slow[-1]),d*(slow[-1]-slow[-6]),d*(c[-1]-ema[-1]))<=0:return
    ranges=[max(x[2],p)-min(x[3],p) for x,p in zip(b[-14:],c[-15:-1])]
    atr=mean(ranges)
    if not atr or not 0<ranges[-1]<2.6*atr or b[-1][2]==b[-1][3]:return
    price=quote[1]
    if abs(price-c[-1])>.4*atr or not 0<d*(price-ema[-1])<2.5*atr:return
    u,digits,fx=market.contract(s,price,rates)
    if s in market.TR_STOCK:
        from bist_feed import size
        plan=size(s,round(price,digits),d,atr,fx)
        if plan:u=plan.pop('unit')
    else:plan=strategy.fixed_plan(round(price,digits),d,digits,u,fx)
    if not plan:return
    cost=quality.friction(s,price)/abs(plan['entry']-plan['sl'])
    if cost>.18:return
    diff=[x-y for x,y in zip(c[-14:],c[-15:-1])]
    efficiency=d*sum(diff)/(sum(map(abs,diff)) or 1)
    if efficiency<=0:return
    score=round(25*min(1,abs(ema[-1]-slow[-1])/atr)+25*efficiency+
                15*(d*(c[-1]-c[-2])>0)+15*(b[-1][5]>median(x[5] for x in b[-21:-1]))+
                10*(ranges[-1]<=1.5*atr)+10*(1-cost/.18))
    return dict(**plan,symbol=s,tf='M15',term='Kısa',bar=b[-1][0],sign=d,score=score,
                status='puanlandı',model='EMA devam',cost_r=cost,lab='EMA devam',shadow=True,
                version=6,atr=atr,unit=u,fx=fx,start=now,cursor=now,end=now+43200,quote=quote[0],
                regime='EMA devam',flags={},hour=datetime.fromtimestamp(now,TR).hour,topic='Teknik')

def challenger_rows(shadow):
    return [r for r in shadow if r.get('lab')=='Alternatif puan' and not r.get('paired')
            and r.get('validation')==1 and r.get('shadow')]
