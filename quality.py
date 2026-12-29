"""Independent risk and market quality checks. No order placement."""
from statistics import median
from strategy import US,TR_STOCK,ema,day
from collections import Counter

def friction(symbol,price):
    # Scenario for the complete round trip, in price units. Not an observed spread.
    if symbol.endswith('-USD'):return price*.001
    bps={'EURUSD':1.2,'USDJPY':1.5,'GBPUSD':1.8,'XAUUSD':2,'XAGUSD':6,
         'WTI':5,'BRENT':5,'NATGAS':12,'USDZAR':10,'USDTRY':15}
    return price*bps.get(symbol,12 if symbol in TR_STOCK else 4)/10000

def setup(bars,a,plan,cost):
    """Inputs stop at the completed signal candle."""
    d=a['sign']
    atr=a['atr']
    entry=plan['entry']
    risk=abs(entry-plan['sl'])
    if not risk or any(x[0]>=y[0] for x,y in zip(bars,bars[1:])):return None
    c=[b[4] for b in bars]
    if abs(entry-c[-1])>.4*atr:return None
    spans=[max(b[2],p)-min(b[3],p) for b,p in zip(bars[-60:],c[-61:-1])]
    base=median(spans[:-1])
    if not base or not .45<=atr/base<=2.8 or spans[-1]>2.6*atr:return None
    _,o,h,l,cl,_=bars[-1]
    if h<=l or (h-cl if d==1 else cl-l)>.35*(h-l):return None
    if cost>.18*risk:return None
    er=abs(c[-1]-c[-15])/max(1e-12,sum(abs(x-y) for x,y in zip(c[-14:],c[-15:-1])))
    # Use the last 100 completed candles as 25 non-overlapping four-bar blocks.
    coarse=c[-100:][3::4]
    slow=ema(coarse,16)
    fast=ema(coarse,6)
    trend=d*(fast[-1]-slow[-1])>0 and d*(slow[-1]-slow[-4])>0
    # Nearby confirmed swing barriers between entry and target.
    side=2 if d==1 else 3
    extrema=[]
    for i in range(len(bars)-80,len(bars)-3):
        p=bars[i][side]
        if d*p>=max(d*b[side] for b in bars[i-2:i+3]) and .1*atr<d*(p-entry)<abs(plan['tp']-entry):
            extrema.append(p)
    room=not extrema
    body=abs(cl-o)/(h-l)
    score=sum((trend,er>=.25,room,body>=.55,a['vol']>=1.1 or not any(b[5] for b in bars[-21:]),
               .65<=atr/base<=1.8))
    return dict(quality=score,efficiency=round(er,3),trend_ok=trend,room=room,
                cost_r=round(cost/risk,4),strong=trend and score>=5)

def bucket(s):
    if s.endswith('-USD'):return 'crypto'
    if s in ('XAUUSD','XAGUSD','XPTUSD','XPDUSD'):return 'metal'
    if s in ('BRENT','WTI'):return 'oil'
    if s in US+['NASDAQ','SP500']:return 'us'
    if s in TR_STOCK:return 'bist'
    return s

def portfolio(records,s,d,now,quotes=None):
    active=[r for r in records if not r.get('result')]
    if any(bucket(r['symbol'])==bucket(s) and r['sign']==d for r in active):
        if not quotes or s not in US+TR_STOCK:return False
        from evaluation import duplicate_exposure
        if duplicate_exposure(records,s,d,quotes):return False
    def usd(k,sign):
        return sign if k.startswith('USD') else -sign if k.endswith('USD') else 0
    exposure=usd(s,d)
    if exposure and sum(usd(r['symbol'],r['sign'])==exposure for r in active)>=2:return False
    losses=[r for r in records if r.get('result')=='SL' and day(r.get('closed',r['start']))==day(now)]
    return not any(r['symbol']==s and now-r.get('closed',r['start'])<3*3600 for r in losses)

def report(records):
    counts=Counter(r.get('result','Açık') for r in records)
    done=[r for r in records if r.get('result')]
    known=sorted([r for r in done if r.get('net_r') is not None],key=lambda r:r['closed'])
    equity=peak=dd=0
    for r in known:
        equity+=r['net_r']
        peak=max(peak,equity)
        dd=max(dd,peak-equity)
    pos=sum(max(0,r['net_r']) for r in known)
    neg=sum(max(0,-r['net_r']) for r in known)
    return {'profit_factor':round(pos/neg,3) if neg else None,'counts':dict(counts),'n':len(done),'priced':len(known),
            'tp_all':round(counts['TP']/len(done),4) if done else None,
            'sum_r':round(equity,3),'max_dd_r':round(dd,3),
            'mean_r':round(equity/len(known),4) if known else None}


def breakdown(rows):
    result={'total':report(rows)}
    for field in ('symbol','term','sign','tf','version'):
        result[field]={str(k):report([r for r in rows if r.get(field)==k])
                       for k in {r.get(field) for r in rows}}
    return result
