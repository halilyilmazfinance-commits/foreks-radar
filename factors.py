"""Auxiliary context. Missing observations never imply a directional view."""
from concurrent.futures import ThreadPoolExecutor
import time,math,re
from datetime import datetime
import market,metalfeed,feeds_v5
from strategy import US,TR_STOCK

def index_cost(s,q):
    # Indicative CFD spread only. Never replace the underlying cash index or its bars.
    code={'NASDAQ':'USTEC','DAX':'DE30'}[s]
    x=market.read('https://biquote.io/api/'+code)
    t=metalfeed.stamp(x['timestamp'])
    bid,ask=x['bid'],x['ask']
    if (x['symbol']!=code or x['stale'] is not False or x['marketState']!='open' or
        not 0<bid<ask<bid*1.002 or not 0<=time.time()-t<=90 or abs(t-q[0])>90
        or abs((bid+ask)/2/q[1]-1)>.001):return None
    return [t,q[0],q[1],round(ask-bid+.02,6)]

def friction(db,s,q,normal):
    if s in metalfeed.METALS:return metalfeed.cost(db,s,q,normal)
    x=db.get('index_quotes',{}).get(s)
    if x and 0<=time.time()-x[0]<=90 and tuple(x[1:3])==tuple(q[:2]):return x[3]
    return normal

def crypto(db,coins):
    prev=db.get('derivatives',{})
    def get(job):
        s,k,url=job
        try:
            x=market.read(url)
            now=time.time()
            if k=='dominance':
                data=x['data']
                t=data['updated_at']
                value=data['market_cap_percentage']['btc']
                if not 0<value<100 or not 0<=now-t<=3600:return
            elif k=='liquidations':
                events=[r for block in x['data'] if block.get('uly')==s[:-4]+'-USDT'
                        for r in block['details'] if 0<=now-float(r['ts'])/1000<=3600]
                if not events:return
                value=len(events)
                t=now
            else:
                if x['symbol']!=s[:-4]+'USDT':return
                t=x['time']/1000
                if not 0<=now-t<=300:return
                value=float(x[k])
            if math.isfinite(value):return s,k,value,t
        except Exception:return
    jobs=[('BTC-USD','dominance','https://api.coingecko.com/api/v3/global')]
    for s in coins:
        if not re.fullmatch('[A-Z0-9]{2,10}-USD',s):continue
        for key,api in [('lastFundingRate','premiumIndex'),('openInterest','openInterest')]:
            jobs.append((s,key,'https://fapi.binance.com/fapi/v1/'+api+'?symbol='+s[:-4]+'USDT'))
        jobs.append((s,'liquidations','https://www.okx.com/api/v5/public/liquidation-orders?instType=SWAP&uly='+s[:-4]+'-USDT&state=filled&limit=20'))
    with ThreadPoolExecutor(6) as pool:
        for result in pool.map(get,jobs):
            if not result:continue
            s,k,val,t=result
            old=prev.setdefault(s,{}).get(k,{})
            if old.get('t',0)>=t:continue
            obs={'value':val,'t':t}
            if old and 0<t-old['t']<=7200:obs['delta']=val-old['value']
            prev[s][k]=obs
    db['derivatives']=prev

def context(s,items,quotes,db,now):
    tr=s in TR_STOCK
    basket=TR_STOCK if tr else US if s in US or s=='NASDAQ' else []
    moves=[]
    for k in basket:
        if k not in quotes:continue
        rows=[x for x in quotes[k][2] if 900<=now-x[0]<=5400]
        if len(rows)>=4 and rows[-1][0]-rows[-4][0]==2700:moves.append(rows[-1][4]>rows[-4][1])
    out={}
    if len(moves)>=8:out['breadth']=round(sum(moves)/len(moves),3)
    if s.endswith('-USD'):
        for key in (s,'BTC-USD'):
            for k,v in db.get('derivatives',{}).get(key,{}).items():
                if (k=='dominance' or key==s) and 0<=now-v['t']<=(3600 if k=='dominance' else 900):
                    out[k]=v
    topics={'XAUUSD':r'geopolit|jeopolit|missile|füze|savaş','XAGUSD':r'industrial demand|sanayi talebi|solar demand',
            'WTI':r'opec|eia|crude oil|petrol stok','DAX':r'ecb|dax|ifo|almanya|german pmi',
            'NASDAQ':r'tech stocks|nasdaq|yapay zek.a?'}
    pattern=topics.get(s)
    if tr:pattern=r'\b'+s+r'\b.{0,55}(kap|bilanço|yabancı|kâr)|(?:kap|bilanço|yabancı).{0,55}\b'+s+r'\b'
    if pattern:out['relevant_news']=sum(bool(re.search(pattern,title,re.I)) for t,_,title,_ in items if 0<=now-t<10800)
    return out

def caution(x):
    if abs(x.get('lastFundingRate',{}).get('value',0))>.001:return 'yüksek_fonlama'
    oi=x.get('openInterest',{})
    if oi.get('value',0)>0 and abs(oi.get('delta',0))/oi['value']>.12 and x.get('liquidations',{}).get('value',0)>=10:return 'tasfiye_riski'
