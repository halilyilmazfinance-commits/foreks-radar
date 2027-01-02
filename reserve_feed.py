"""Public fallback feeds. No derived instruments, cached prices or synthetic bars."""
from datetime import datetime
from zoneinfo import ZoneInfo
from math import isfinite
import re,time,urllib.parse
import market

ERRORS=(OSError,ValueError,TypeError,IndexError,KeyError,OverflowError,AttributeError)

def limited(fn,seconds=2.5):
    until=time.monotonic()+seconds
    previous=market.budget.get()
    token=market.budget.set(min(previous,until) if previous is not None else until)
    try:
        if market.budget.get()>time.monotonic()+.1:return fn()
    except ERRORS:
        return None
    finally:market.budget.reset(token)

def stamp(value):
    dt=datetime.fromisoformat(value.replace('Z','+00:00'))
    if dt.tzinfo is None:raise ValueError('timezone')
    return dt.timestamp()

def valid(t,p,age=300):
    return (type(t) in (int,float) and type(p) in (int,float) and isfinite(t) and
            isfinite(p) and 0<p and 0<=time.time()-t<=age)

def coinbase(s):
    x=market.read('https://api.exchange.coinbase.com/products/'+s+'/ticker')
    p=float(x['price'])
    if not 0<float(x['bid'])<=float(x['ask'])<=float(x['bid'])*1.01:return
    if abs(p/float(x['bid'])-1)>.015:return
    return stamp(x['time']),p,[]

def kraken(s,method,params=''):
    base={'BTC':'XBT','DOGE':'XDG'}.get(s[:-4],s[:-4])
    pair=base+'USD'
    data=market.read('https://api.kraken.com/0/public/'+method+'?pair='+pair+params)
    if data['error']:raise ValueError('kraken')
    entries=[(k,v) for k,v in data['result'].items() if k!='last']
    if len(entries)!=1 or entries[0][0] not in (pair,'X'+base+'ZUSD',base+'ZUSD'):
        raise ValueError('pair')
    return entries[0][1]

def last_trade(s):
    row=kraken(s,'Trades','&count=1')[-1]
    return float(row[2]),float(row[0]),[]

def crypto_bars(s,tf,now,reference):
    if not re.fullmatch('[A-Z0-9]{1,16}-USD',s):return []
    sec=market.SECONDS.get(tf,60)
    if sec not in (60,300,900,1800,3600,14400,86400,604800):return []
    def load(provider):
        if provider=='Coinbase':
            if sec not in (60,300,900,3600,86400):return []
            raw=market.read(f'https://api.exchange.coinbase.com/products/{s}/candles?granularity={sec}')
            rows=[[int(t),float(o),float(h),float(l),float(c),float(v)] for t,l,h,o,c,v in raw]
        else:
            raw=kraken(s,'OHLC','&interval='+str(sec//60))
            rows=[[int(t),float(o),float(h),float(l),float(c),float(v)] for t,o,h,l,c,_,v,_ in raw[:-1]]
        rows=sorted(b for b in rows if b[0]+sec<=now)[-150:]
        if len(rows)<100 or now-rows[-1][0]>=2*sec:return []
        if any(b[0]-a[0]!=sec for a,b in zip(rows,rows[1:])):return []
        if any(not all(map(isfinite,b)) or b[0]%sec or b[5]<0 or not 0<b[3]<=min(b[1],b[4])<=max(b[1],b[4])<=b[2] for b in rows):return []
        if not abs(rows[-1][4]/reference-1)<(.05 if sec<=3600 else .15):return []
        print('Yedek kripto grafiği',s,tf,provider)
        return rows
    return limited(lambda:load('Coinbase')) or limited(lambda:load('Kraken')) or []

def biquote(s):
    data=market.read('https://biquote.io/api/'+s)
    if data['symbol']!=s or data['stale'] is not False or data['marketState']!='open':return
    b,a=float(data['bid']),float(data['ask'])
    t=stamp(data['timestamp'])
    if valid(t,b,120) and 0<b<a<b*1.005:return t,(a+b)/2,[]

def nasdaq(s):
    symbol={'NASDAQ':'NDX','SP500':'SPX'}.get(s,s)
    kind='index' if s in ('NASDAQ','SP500') else 'stocks'
    data=market.read(f'https://api.nasdaq.com/api/quote/{symbol}/info?assetclass={kind}')['data']
    x=data['primaryData']
    if data['symbol']!=symbol or x['isRealTime'] is not True or data['marketStatus']!='Open':return
    value=x['lastTradeTimestamp']
    if not value.endswith(' ET'):return
    dt=datetime.strptime(value[:-3],'%b %d, %Y %I:%M %p').replace(tzinfo=ZoneInfo('America/New_York'))
    return dt.timestamp(),float(x['lastSalePrice'].replace('$','').replace(',','')),[]

def spark(s):
    symbol=market.source(s)
    url='https://query1.finance.yahoo.com/v7/finance/spark?range=1d&interval=5m&symbols='
    row=market.read(url+urllib.parse.quote(symbol,safe=''))['spark']['result'][0]
    meta=row['response'][0]['meta']
    if row['symbol']!=symbol or meta['symbol']!=symbol:return
    return meta['regularMarketTime'],meta['regularMarketPrice'],[]

def routes(s):
    if s in market.SPOT:
        yield 'Biquote spot',lambda:biquote(s)
        return
    if s.endswith('-USD'):
        if not re.fullmatch('[A-Z0-9]{1,16}-USD',s):return
        yield 'Coinbase USD',lambda:coinbase(s)
        yield 'Kraken USD',lambda:last_trade(s)
    elif s in market.US or s in ('NASDAQ','SP500'):
        yield 'Nasdaq',lambda:nasdaq(s)
    elif s not in market.TICKERS and s not in market.TR_STOCK and len(s)==6:
        yield 'Biquote FX',lambda:biquote(s)
        def inverse():
            import feeds_v5
            t,p=feeds_v5.swiss(s[3:]+s[:3])
            return t,1/p,[]
        yield 'Swissquote ters parite',inverse
    yield 'Yahoo Spark '+market.source(s),lambda:spark(s)

def quote(s,age=300,reference=None):
    for name,load in routes(s):
        q=limited(load)
        if not q or not valid(q[0],q[1],age):continue
        if reference and abs(q[1]/reference-1)>.05:
            print('Yedek fiyat uyuşmazlığı',s,name)
            continue
        print('Yedek fiyat',s,name)
        return q,name
    return None,None
