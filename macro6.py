"""Archive public calendar snapshots. Never impute missing releases."""
from datetime import datetime,timedelta,timezone
import re,math,time,market,feeds_v5
from strategy import US,TR_STOCK

def number(v):
    m=re.fullmatch(r'([+-]?[0-9]+(?:\.[0-9]+)?)([KMB%]?)',str(v).replace(',','').strip())
    if m:return float(m[1])*{'K':1000,'M':1e6,'B':1e9,'%':.01,'':1}[m[2]]

def release(row):
    # Use the exact prior reference month for US payrolls, CPI and unemployment.
    keys={'Non-Farm Employment Change':'CES0000000001','CPI m/m':'CUSR0000SA0','Unemployment Rate':'LNS14000000'}
    key=keys.get(row['name'])
    if not key or row['ccy']!='USD':return
    import reserve_feed
    for version in ('v2','v1'):
        data=reserve_feed.limited(lambda:market.read('https://api.bls.gov/publicAPI/'+version+'/timeseries/data/'+key)['Results']['series'][0],4)
        if isinstance(data,dict) and data.get('seriesID')==key and data.get('data'):break
    else:return
    values={(int(x['year']),int(x['period'][1:])):float(x['value']) for x in data['data'] if x['period'].startswith('M')}
    dt=datetime.fromtimestamp(row['t'],timezone.utc).date().replace(day=1)
    vals=[]
    for _ in range(3):
        dt=(dt-timedelta(days=1)).replace(day=1)
        vals.append(values[dt.year,dt.month])
    def metric(a,b):
        if key.startswith('CES'):return round(a-b)*1000
        if key.startswith('CU'):return round((a/b-1)*100,1)/100
        return a/100
    return metric(*vals[:2]),metric(*vals[1:])

def refresh(db,now):
    table=db.setdefault('macro',{})
    if now-db.get('macro_at',0)>=1800:
        data=feeds_v5.attempt(lambda:market.read('https://nfs.faireconomy.media/ff_calendar_thisweek.json'))
        if isinstance(data,list):
            db['macro_at']=now
            for item in data:
                try:
                    t=datetime.fromisoformat(item['date']).timestamp()
                    impact={'High':3,'Medium':2,'Low':1}.get(item['impact'])
                    if not impact:continue
                    name,ccy=item['title'],item['country']
                    key=f'{ccy}/{name}/{t}'
                    row=table.setdefault(key,dict(name=name,ccy=ccy,t=t,stars=impact,first_seen=now))
                    if now<t or 'previous' not in row:
                        row.update(previous=number(item.get('previous')),forecast=number(item.get('forecast')))
                    if now>=t and number(item.get('actual')) is not None:
                        row.update(actual=number(item['actual']),revised=number(item.get('previous')))
                except (ValueError,TypeError,KeyError):continue
    for key,r in list(table.items()):
        if now-r['t']>30*86400:del table[key];continue
        if 0<=now-r['t']<=86400 and 'actual' not in r and now-r.get('attempt',0)>1800:
            r['attempt']=now
            result=feeds_v5.attempt(lambda:release(r))
            if result:r.update(actual=result[0],revised=result[1])
        if r.get('actual') is not None and r.get('forecast') is not None:r['surprise']=round(r['actual']-r['forecast'],7)
        if r.get('revised') is not None and r.get('previous') is not None:r['revision']=round(r['revised']-r['previous'],7)
    return list(table.values())

def context(s,rows,now,quotes):
    cur={'USD'} if s in US or s in ('NASDAQ','SP500','WTI','BRENT') else {'TRY'} if s in TR_STOCK else {s[:3],s[3:]}
    if s=='DAX':cur={'EUR'}
    if s.endswith('-USD'):cur={'USD'}
    related=[r for r in rows if r['ccy'] in cur and -1800<=now-r['t']<=10800]
    for row in related:
        if s not in quotes:continue
        t,p,_=quotes[s]
        age=t-row['t']
        obs=row.setdefault('prices',{}).setdefault(s,{})
        if -1800<=age<0:obs['pre']=p
        if 0<=age<=1800 and 'pre' in obs:
            obs.update(post=p,return_pct=round(100*(p/obs['pre']-1),4))
    block=any(r['stars']==3 and abs(now-r['t'])<=1800 for r in related)
    best=max(related,key=lambda x:(x['stars'],x['t']),default=None)
    return block,best
