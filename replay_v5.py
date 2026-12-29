"""Technical subset only. Missing contemporaneous news/factors receive no points."""
import replay,market,v5,quality,sessions,sys
from pathlib import Path
from strategy import levels
from datetime import datetime,timezone

def scan(s,rows,fx):
    idle=0
    for i in range(150,len(rows)-48):
        t,p=rows[i][:2]
        if t<idle or rows[i-1][0]!=t-900 or not sessions.ready(s,(t,p,[]),t):continue
        b=rows[i-150:i]
        a=v5.features(b)
        if not a or s=='DAX' and t not in fx:continue
        u,digits,rate=market.contract(s,p,{'USDJPY':p,'EURUSD':fx.get(t)})
        d=a['sign']
        plan=levels(p,0,a,10**-digits,digits,lambda x:(x-p)*d*u*rate)
        if not plan:continue
        cost=quality.friction(s,p)
        risk=abs(p-plan['sl'])
        q=quality.setup(b,a,plan,cost)
        if cost>.18*risk or abs(p-b[-1][4])>.4*a['atr']:continue
        r=dict(**a,**plan,symbol=s,start=t,room=bool(q and q['room']))
        if v5.score(r,0,{},0,True)<70:continue
        price=None
        for j,(ts,o,h,l,c,_) in enumerate(rows[i:i+48]):
            if ts!=t+900*j:break
            stop=d*((l if d==1 else h)-r['sl'])<=0
            tp=d*((h if d==1 else l)-r['tp'])>=0
            if d*(o-r['sl'])<=0:tag,price='SL',o
            elif d*(o-r['tp'])>=0:tag,price='TP',r['tp']
            elif tp and stop:break
            elif stop:tag,price='SL',r['sl']
            elif tp:tag,price='TP',r['tp']
            elif j==47:tag,price='Süre doldu',c
            if price is not None:break
        r.update(closed=ts+900,result=tag if price is not None else 'Belirsiz',
                 net_r=None if price is None else (d*(price-p)-cost)/risk)
        idle=max(t+7200,r['closed'])
        yield r

if __name__=='__main__':
    sets={s:replay.load(Path(sys.argv[1]),s) for s in replay.ASSETS}
    fx={x[0]+900:x[4] for x in sets['EURUSD']}
    start=max(b[150][0] for b in sets.values())
    end=min(b[-1][0] for b in sets.values())
    split=start+.6*(end-start)
    print([datetime.fromtimestamp(t,timezone.utc).isoformat() for t in (start,split,end)])
    signals=[r for s,b in sets.items() for r in scan(s,b,fx)]
    for l,h in [(start,split),(split,end)]:
        rows=[r for r in signals if l<=r['start'] and r['start']+43200<=h]
        print('All',quality.report(rows))
        print('Baseline 80+',quality.report([r for r in rows if r['baseline'] and r['score']>=80]))
        print('Features',len(v5.report(rows)['features']))
