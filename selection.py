"""One independent shortlist per scan. Conditional plans never enter the sender."""
from math import isfinite
from statistics import mean
from strategy import ema,levels,priority
import market,quality

MIN_POOL=20
FLOOR=70

def scans(symbol,terms):
    base=market.frame(symbol,'Kısa')
    extra=[(term,market.frame(symbol,term)) for term in terms[1:]]
    frames=[('Kısa',base)]
    if symbol in ('XAUUSD','XAGUSD'):
        frames.extend(('Kısa',tf) for tf in ('M15','M30','M5'))
    elif symbol not in market.SPOT:
        frames.extend(('Kısa',x) for x in ('M15','H1','M30','M5') if x!=base and x not in {t for _,t in extra})
    return frames+extra

def preview(symbol,term,tf,bars,q,rates):
    # Directional hypotheses at current quotes, without publishing unconfirmed setups.
    if len(bars)<100 or any(not all(map(isfinite,x)) or not 0<x[3]<=min(x[1],x[4])<=max(x[1],x[4])<=x[2] or x[5]<0 for x in bars):return
    closes=[b[4] for b in bars]
    atr=mean(max(b[2],p)-min(b[3],p) for b,p in zip(bars[-14:],closes[-15:-1]))
    if not atr or bars[-1][2]==bars[-1][3]:return
    sign=1 if ema(closes,20)[-1]>ema(closes,50)[-1] else -1
    unit,digits,fx=market.contract(symbol,q[1],rates)
    price=round(q[1],digits)
    if abs(price-closes[-1])>atr:return
    # The 20-bar boundary is a conditional entry, never a reported fill.
    boundary=(max(b[2] for b in bars[-20:]) if sign>0 else min(b[3] for b in bars[-20:]))
    entry=round(boundary+sign*max(.1*atr,10**-digits),digits)
    if sign*(entry-price)<=0:return
    if symbol in market.TR_STOCK:
        from bist_feed import size,tick
        step=tick(round(entry*100))
        entry=round(round(entry*100/step)*step/100,2)
        if sign*(entry-boundary)<=0:return
        plan=size(symbol,entry,sign,atr,fx)
    else:plan=levels(entry,0,dict(sign=sign,level=boundary,atr=atr),digits,unit,fx)
    if not plan:return
    cost=quality.friction(symbol,price)/abs(entry-plan['sl'])
    return dict(symbol=symbol,term=term,tf=tf,bar=bars[-1][0],sign=sign,entry=entry,
                tp=plan['tp'],sl=plan['sl'],cost_r=round(cost,4),status='koşullu')

def order(r,records,now):
    # Score is primary. Break ties with lower modeled friction and stronger alignment.
    return (r['score'],-r.get('cost_r',1),r.get('aligned',0),int(bool(r.get('event'))),
            priority(r['symbol'],records,now),r['term']=='Kısa')

def record(pool,r):
    key=(r['symbol'],r['tf'])
    pool[key]={k:r.get(k) for k in ('symbol','term','tf','bar','sign','entry','tp','sl','cost_r','score','grade','aligned','event') if k in r}
    pool[key]['status']='puanlandı'

def ready(pool):
    return len(pool)>=MIN_POOL

def allowed_model(r):
    if r.get('entry_mode')=='Geri çekilme bekle':return False
    if r['baseline']:return True
    # Only a closed, confirmed EMA retest can qualify beyond the original breakout.
    f=r.get('flags',{})
    return bool(r.get('regime','').endswith('Trend dönüş testi') and r.get('strong')
        and r.get('room') and r.get('aligned',0)>=9 and r.get('body',0)>.35
        and all(f.get(k) for k in ('EMA','DI','ADX','Supertrend','ATR'))
        and r.get('axes',{}).get(r.get('confirm_tf'))==r['sign'])
