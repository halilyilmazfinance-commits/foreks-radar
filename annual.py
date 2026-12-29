"""Hourly technical comparison, no live publication. Times UTC, first hour after a closed signal."""
from pathlib import Path
from datetime import datetime,timezone
from concurrent.futures import ProcessPoolExecutor
from bisect import bisect_right
import json,sys,time
import market,quality,v5,selection,evaluation,strategy
from functools import lru_cache

EXTRA_US='WMT MU CSCO PLTR COST PANW INTC TXN CRWD AMGN AMAT LIN LRCX SHOP GILD PEP KLAC TMUS'.split()
for symbol in EXTRA_US:
    if symbol not in strategy.US:strategy.US.append(symbol)

@lru_cache(None)
def load(folder,s):
    rows=json.loads((Path(folder)/s).read_text())
    if any(a[0]>=b[0] for a,b in zip(rows,rows[1:])):raise ValueError(s)
    return rows

def scan(args):
    folder,s,start,end=args
    rows=load(folder,s)
    cur=market.conversion_symbol(s)
    fx=load(folder,cur) if cur else []
    times=[x[0]+3600 for x in fx]
    days=market.aggregate(rows,86400)
    stamps=[x[0]+86400 for x in days]
    modes={k:[] for k in ('all','legacy','challenger')}
    for i in range(150,len(rows)):
        t,p=rows[i][:2]
        if t<start or t+43200>end or rows[i-1][0]+3600!=t:continue
        if all(a and a[-1]['closed']>t for a in modes.values()):continue
        b=rows[i-150:i]
        a=v5.features(b)
        if not a:continue
        rates={}
        if cur:
            k=bisect_right(times,t)-1
            if k<0 or t-times[k]>3600:continue
            rates[cur]=fx[k][4]
        u,di,f=market.contract(s,p,rates)
        plan=strategy.levels(round(p,di),0,a,di,u,f)
        if not plan:continue
        d=a['sign']
        risk=abs(plan['entry']-plan['sl'])
        cost=quality.friction(s,p)
        if cost>.18*risk or abs(p-b[-1][4])>.4*a['atr']:continue
        check=quality.setup(b,a,plan,cost) or {}
        r=dict(**a,**plan,symbol=s,term='Kısa',start=t,room=bool(check.get('room')),cost_r=cost/risk,version=6)
        r['aligned']=3*sum(bool(a['flags'][k]) for k in ('MTF','coarseSlope'))
        n=v5.score(r,0,{},0,True)
        z=bisect_right(stamps,t)
        vol=evaluation.ranges(days[max(0,z-121):z],t)
        pro=evaluation.evaluate(r,b,vol,modes['all'][-200:])
        price=None
        for j,(ts,o,h,l,c,_) in enumerate(rows[i:i+12]):
            if ts!=t+3600*j or not 0<l<=min(o,c)<=max(o,c)<=h:break
            sl=d*((l if d==1 else h)-r['sl'])<=0
            tp=d*((h if d==1 else l)-r['tp'])>=0
            if d*(o-r['sl'])<=0:tag,price='SL',o
            elif d*(o-r['tp'])>=0:tag,price='TP',r['tp']
            elif sl and tp:break
            elif sl:tag,price='SL',r['sl']
            elif tp:tag,price='TP',r['tp']
            elif j==11:tag,price='Süre doldu',c
            if price is not None:break
        row=dict(symbol=s,regime=r['regime'],sign=d,start=t,closed=ts+3600 if price is not None else t+43200,
                score=n,alt=pro['score'],cost_r=cost/risk,loss=plan['loss'],result=tag if price is not None else 'Belirsiz',
                net_r=None if price is None else (d*(price-r['entry'])-cost)/risk)
        for key,ok in [('all',True),('legacy',a['baseline'] and n>=70),('challenger',a['baseline'] and pro['score']>=70 and not pro['blocked'])]:
            arr=modes[key]
            if ok and (not arr or t>=max(arr[-1]['closed'],arr[-1]['start']+7200)):arr.append(row)
    print(s,len(modes['all']),flush=True)
    return modes

def report(folder,end):
    start=end-365*86400
    files=sorted(p.name for p in Path(folder).iterdir() if p.is_file() and (p.name in strategy.SYMBOLS+EXTRA_US or p.name.endswith('-USD')))
    files=[s for s in files if load(folder,s)[150][0]<=start and load(folder,s)[-1][0]>=end-4*86400]
    with ProcessPoolExecutor(5) as pool:results=list(pool.map(scan,[(folder,s,start,end) for s in files]))
    split=start+219*86400
    out=dict(start=start,end=end,split=split,symbols=files)
    for name,lo,hi in [('year',start,end),('holdout',split,end)]:
        out[name]={key:evaluation.metrics([x for group in results for x in group[key] if x['start']>=lo and x['closed']<=hi]) for key in results[0]}
    return out
if __name__=='__main__':
    result=report(sys.argv[1],int(datetime.fromisoformat(sys.argv[2]).replace(tzinfo=timezone.utc).timestamp()))
    Path(sys.argv[3]).write_text(json.dumps(result,ensure_ascii=False,indent=2))
