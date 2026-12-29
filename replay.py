"""M15 comparison on a chronological split. Uses only past candles for each decision."""
import json,sys
from pathlib import Path
from datetime import datetime,timezone
import market,quality
from strategy import analyse,levels

ASSETS={'EURUSD':'EURUSD=X','GBPUSD':'GBPUSD=X','USDJPY':'JPY=X','WTI':'CL=F',
        'BRENT':'BZ=F','NASDAQ':'^NDX','DAX':'^GDAXI','NVDA':'NVDA','AAPL':'AAPL','MSFT':'MSFT'}

def load(folder,s):
    key=ASSETS[s]
    path=folder/(key+'.json')
    if not path.exists():
        data=market.read('https://query1.finance.yahoo.com/v8/finance/chart/'+key+'?range=60d&interval=15m')['chart']['result'][0]
        path.write_text(json.dumps(data))
    data=json.loads(path.read_text())
    if data['meta']['symbol'] not in ({key,'USDJPY=X'} if s=='USDJPY' else {key}):
        raise ValueError('Unexpected historical instrument')
    q=data['indicators']['quote'][0]
    return [[t,o,h,l,c,v or 0] for t,o,h,l,c,v in zip(data['timestamp'][:-1],*(q[k] for k in
            ['open','high','low','close','volume'])) if None not in (o,h,l,c)]

def scan(s,rows,fx):
    out=[]
    for i in range(150,len(rows)):
        b=rows[i-150:i]
        start,p=rows[i][:2]
        if start-b[-1][0]!=900:continue
        a=analyse(b)
        if not a:continue
        d=a['sign']
        if s=='DAX' and start not in fx:continue
        units,digits,rate=market.contract(s,p,{'USDJPY':p,'EURUSD':fx.get(start,1)})
        plan=levels(p,0,a,10**-digits,digits,lambda v:(v-p)*d*units*rate)
        if not plan:continue
        cost=quality.friction(s,p)
        check=quality.setup(b,a,plan,cost)
        until=start+43200
        end=start
        if rows[-1][0]+900<until:continue
        for t,o,h,l,c,v in rows[i:i+48]:
            if t>=until:break
            end=t+900
            stop=l<=plan['sl'] if d==1 else h>=plan['sl']
            tp=h>=plan['tp'] if d==1 else l<=plan['tp']
            if stop:
                tag='Belirsiz' if tp else 'SL'
                price=min(o,plan['sl']) if d==1 else max(o,plan['sl'])
                break
            if tp:
                tag='TP'
                price=plan['tp']
                break
            tag='Süre doldu'
            price=c
        if tag=='Süre doldu':end=until
        risk=abs(plan['sl']-p)
        out.append(dict(start=start,closed=end,symbol=s,result=tag,net_r=(d*(price-p)-cost)/risk,
                        gross_r=d*(price-p)/risk,cost=cost/risk,
                        guard=cost<=.18*risk and abs(p-b[-1][4])<=.4*a['atr'],check=bool(check),strong=bool(check and check['strong'])))
    return out

def evaluate(signals,mode):
    selected=[]
    idle={}
    for x in sorted(signals,key=lambda r:r['start']):
        s=x['symbol']
        if x['start']<idle.get(s,0) or mode and not x[mode]:continue
        selected.append(x)
        idle[s]=max(x['closed'],x['start']+7200)
    return selected

def metrics(rows):
    r=quality.report(rows)
    r['stress_r']=round(sum(x['net_r']-x['cost'] for x in rows),3)
    r['gross_r']=round(sum(x['gross_r'] for x in rows),3)
    return r

if __name__=='__main__':
    folder=Path(sys.argv[1] if len(sys.argv)>1 else 'prices')
    folder.mkdir(exist_ok=True)
    sets={s:load(folder,s) for s in ASSETS}
    start=max(rows[150][0] for rows in sets.values())
    end=min(rows[-1][0]+900 for rows in sets.values())
    split=start+int((end-start)*.60)
    print('UTC',*[datetime.fromtimestamp(t,timezone.utc).isoformat() for t in (start,split,end)])
    fx={b[0]+900:b[4] for b in sets['EURUSD']}
    signals=[r for s,rows in sets.items() for r in scan(s,rows,fx)]
    for first,last in ((start,split),(split,end)):
        batch=[x for x in signals if first<=x['start'] and x['start']+43200<=last]
        for mode in ('','guard','check','strong'):
            rows=evaluate(batch,mode)
            print(mode or 'original',metrics(rows))
            if mode=='strong':
                for s in sets:
                    group=[x for x in rows if x['symbol']==s]
                    print(s,len(group),round(sum(x['net_r'] for x in group),2))
