"""Indicative quotes for research. No broker connections."""
from datetime import datetime
import time,urllib.parse,urllib.request,json
from strategy import US,TR_STOCK,TERMS
SPOT={'XAUUSD':'XAU','XAGUSD':'XAG','XPDUSD':'XPD','XPTUSD':'XPT'}
TICKERS={'WTI':'CL=F','BRENT':'BZ=F','NATGAS':'NG=F','NASDAQ':'^NDX','DAX':'^GDAXI',
         'COCOA':'CC=F','COFFEE':'KC=F','COPPER':'HG=F','SP500':'^GSPC'}
FRAMES={'M15':('15m','5d'),'H4':('1h','3mo'),'D1':('1d','1y'),
        'W1':('1wk','5y'),'MN1':('1mo','10y'),'M1':('1m','5d')}

def read(url):
    req=urllib.request.Request(url,headers={'User-Agent':'ForeksRadar/1.0'})
    with urllib.request.urlopen(req,timeout=9) as response:
        return json.load(response)

def source(s):
    if s in US:return s
    if s in TR_STOCK:return s+'.IS'
    return TICKERS.get(s,s+'=X')

def yahoo(s,tf):
    iv,span=FRAMES[tf]
    url='https://query1.finance.yahoo.com/v8/finance/chart/'+urllib.parse.quote(source(s),safe='=')+'?range='+span+'&interval='+iv
    data=read(url)['chart']['result'][0]
    meta=data['meta']
    if meta['symbol']!=source(s) and not (s.startswith('USD') and meta['symbol']==s[3:]+'=X'):
        raise ValueError('symbol')
    quote=data['indicators']['quote'][0]
    bars=[]
    for t,*v in zip(data['timestamp'],*(quote[k] for k in ('open','high','low','close','volume'))):
        if None not in v[:4]:
            bars.append([t,*v[:4],v[4] or 0])
    if tf=='H4':bars=aggregate(bars,14400)
    return meta['regularMarketTime'],meta['regularMarketPrice'],bars

def aggregate(rows,seconds):
    out=[]
    for t,o,h,l,c,v in rows:
        start=int(t//seconds)*seconds
        if not out or out[-1][0]!=start:
            out.append([start,o,h,l,c,v])
        else:
            row=out[-1]
            row[2:]=max(row[2],h),min(row[3],l),c,row[5]+v
    return out

def spot(s,cache):
    item=read('https://api.gold-api.com/price/'+SPOT[s])
    if item['symbol']!=SPOT[s] or item['currency']!='USD':raise ValueError('symbol')
    t=datetime.fromisoformat(item['updatedAt'].replace('Z','+00:00')).timestamp()
    price=float(item['price'])
    if not 0<=time.time()-t<300 or price<=0:raise ValueError('stale')
    rows=cache.setdefault(s,[])
    if not rows or t>rows[-1][0]:rows.append([t,price,price,price,price,0])
    del rows[:-5000]
    return t,price,rows

def contract(s,price,rates):
    if s in US+TR_STOCK:
        return 100,2,1 if s in US else 1/rates['USDTRY']
    if s in SPOT:
        return (5000 if s=='XAGUSD' else 100), (3 if s=='XAGUSD' else 2),1
    if s in TICKERS:
        unit,digits={'WTI':(1000,2),'BRENT':(1000,2),'NATGAS':(10000,3),
                     'COCOA':(10,0),'COFFEE':(375,2),'COPPER':(25000,4),
                     'NASDAQ':(20,2),'DAX':(25,2),'SP500':(50,2)}[s]
        return unit,digits,rates['EURUSD'] if s=='DAX' else 1
    currency=s[3:]
    fx=1 if currency=='USD' else rates['GBPUSD'] if currency=='GBP' else 1/rates['USD'+currency]
    return 100000,3 if currency=='JPY' else 5,fx

def closed_bars(s,tf,now,quotes):
    t,p,bars=quotes[s]
    seconds=next(v[1] for v in TERMS.values() if v[0]==tf)
    if s in SPOT:
        bars=aggregate(bars,seconds)
    elif tf!='M15':
        _,_,bars=yahoo(s,tf)
    return [b for b in bars if b[0]+seconds<=now][-150:]
