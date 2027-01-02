"""Indicative quotes for research. No broker connections."""
from datetime import datetime
from math import floor,log10
from contextvars import ContextVar
budget=ContextVar('data_deadline',default=None)
import time,urllib.parse,urllib.request,json
from strategy import US,TR_STOCK,TERMS
SPOT={'XAUUSD':'XAU','XAGUSD':'XAG','XPDUSD':'XPD','XPTUSD':'XPT'}
TICKERS={'WTI':'CL=F','BRENT':'BZ=F','NATGAS':'NG=F','NASDAQ':'^NDX','DAX':'^GDAXI',
         'COCOA':'CC=F','COFFEE':'KC=F','COPPER':'HG=F','SP500':'^GSPC'}
FRAMES={'H1_6M':('1h','6mo'),'H1_1Y':('1h','1y'),'M5':('5m','5d'),'H1':('1h','1mo'),'M30':('30m','1mo'),'M15':('15m','1mo'),'H4':('1h','3mo'),'D1':('1d','1y'),
        'W1':('1wk','5y'),'MN1':('1mo','10y'),'M1':('1m','5d')}

def read(url):
    req=urllib.request.Request(url,headers={'User-Agent':'ForeksRadar/1.0'})
    until=budget.get()
    remaining=until-time.monotonic() if until is not None else 9
    if remaining<.1:raise TimeoutError('source deadline')
    with urllib.request.urlopen(req,timeout=min(9,remaining)) as response:
        return json.load(response)

def source(s):
    if s in US or s.endswith('-USD'):return s
    if s in TR_STOCK:return s+'.IS'
    return TICKERS.get(s,s+'=X')

# Reuse chart responses within a scan only. Live quotes are always pulled again.
charts={}
def chart_rows(s,tf):
    key=(s,tf)
    if key not in charts:charts[key]=yahoo(s,tf)[2]
    return charts[key]

def yahoo(s,tf):
    # Two endpoints of the same provider, not independent confirmations.
    for host in ('query1','query2'):
        try:
            result=_chart(s,tf,host)
            if tf=='M15' and time.time()-result[0]>300 and host=='query1':
                continue
            return result
        except (OSError,ValueError,KeyError,TypeError,IndexError):
            if host=='query2':
                from reserve_feed import limited
                q=limited(lambda:_chart(s,tf,'query1',compact=True))
                if q and q[2]:return q
                raise

def _chart(s,tf,host,compact=False):
    iv,span=FRAMES[tf]
    if compact:
        span={'M1':'5d','M5':'1mo','M15':'5d','M30':'5d','H1':'3mo','H4':'6mo',
              'D1':'2y','W1':'10y','MN1':'max'}.get(tf,'3mo')
    url='https://'+host+'.finance.yahoo.com/v8/finance/chart/'+urllib.parse.quote(source(s),safe='=')+'?range='+span+'&interval='+iv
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

def archive(samples,history):
    """Keep hourly sampled candles beyond the rolling raw observations."""
    for s in SPOT:
        rows=samples.get(s,[])
        if not rows:continue
        candles=history.setdefault(s,[])
        fresh=aggregate(rows,3600)
        if candles and fresh[0][0]<=candles[-1][0]:
            fresh=[b for b in fresh if b[0]>=candles[-1][0]]
            if not fresh:continue
            if fresh[0][0]==candles[-1][0]:
                fresh[0]=aggregate([candles.pop(),fresh[0]],3600)[0]
        candles.extend(fresh)
        del candles[:-30000]

def calendar_bars(rows,tf):
    from datetime import timezone,timedelta
    out=[]
    for t,o,h,l,c,v in rows:
        dt=datetime.fromtimestamp(t,timezone.utc).replace(hour=0,minute=0,second=0,microsecond=0)
        start=(dt.replace(day=1) if tf=='MN1' else dt-timedelta(days=dt.weekday())).timestamp()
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

def conversion_symbol(s):
    if s in TR_STOCK:return 'USDTRY'
    if s=='DAX':return 'EURUSD'
    if s in US or s in SPOT or s in TICKERS or s.endswith('USD') or s.startswith('USD'):return None
    return 'GBPUSD' if s.endswith('GBP') else 'USD'+s[3:]

def contract(s,price,rates):
    if s.endswith('-USD'):
        # Reference lots in coins. Never infer a broker's contract from price.
        units={'BTC':1,'ETH':10,'BNB':10,'XRP':10000,'SOL':100,'TRX':100000,'HYPE':100,
               'ZEC':10,'LEO':1000,'XMR':10,'DOGE':100000,'WBT':100,'LINK':1000,
               'ADA':100000,'XLM':100000,'CC':100000,'BCH':10,'LTC':100,'AVAX':100,
               'DOT':1000,'TON':1000,'SUI':10000,'SHIB':1000000000}
        unit=units.get(s[:-4])
        if unit is None:
            # Synthetic reference only for unlisted coins. Freeze it in the plan.
            # Choose a power of ten near USD 20k so the USD 500 step stays representable.
            unit=10**max(0,min(11,round(log10(20000/price))))
        return unit,min(10,max(2,5-floor(log10(price)))),1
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
    digits=3 if currency=='JPY' else 5
    if s.startswith('USD'):fx=1/round(price,digits)
    elif currency=='USD':fx=1
    elif currency=='GBP':fx=rates['GBPUSD']
    else:fx=1/rates['USD'+currency]
    return 100000,digits,fx

SECONDS={'M5':300,'M15':900,'M30':1800,'H1':3600,'H4':14400,'D1':86400,'W1':604800,'MN1':2678400}

def frame(s,term):
    if term=='Kısa':
        if s in SPOT or s in ('USDTRY','USDZAR','COFFEE','COCOA'):return 'H1'
        if s in TR_STOCK or s in ('NATGAS','COPPER'):return 'M30'
    if term=='Orta' and s in US+TR_STOCK:return 'H1'
    return TERMS[term][0]

def closed_bars(s,tf,now,quotes,history=None):
    t,p,bars=quotes[s]
    seconds=SECONDS[tf]
    if s in SPOT:
        # Only draw observed OHLC. Never fill missing periods with synthetic prices.
        bars=(history or {}).get(s,bars)
        bars=calendar_bars(bars,tf) if tf in ('W1','MN1') else aggregate(bars,seconds)
    elif tf!='M15':
        bars=chart_rows(s,tf)
    if tf=='MN1':
        from datetime import timezone
        dt=datetime.fromtimestamp(now,timezone.utc)
        start=dt.replace(day=1,hour=0,minute=0,second=0,microsecond=0).timestamp()
        return [b for b in bars if b[0]<start][-150:]
    return [b for b in bars if b[0]+seconds<=now][-150:]

def reference():
    """Daily FX sanity check only, never a price used for trade entry."""
    from datetime import date
    try:
        data=read('https://api.frankfurter.dev/v1/latest?base=USD')
        if data['base']=='USD' and 0<=(date.today()-date.fromisoformat(data['date'])).days<=4:
            return dict(data['rates'],USD=1.)
    except (OSError,ValueError,KeyError,TypeError):pass
    # ECB reference data only for a daily sanity check, never an entry price.
    from xml.etree import ElementTree as ET
    try:
        with urllib.request.urlopen('https://www.ecb.europa.eu/stats/eurofxref/eurofxref-daily.xml',timeout=3) as response:
            root=ET.fromstring(response.read(80000))
        cube=next(node for node in root.iter() if 'time' in node.attrib)
        if 0<=(date.today()-date.fromisoformat(cube.attrib['time'])).days<=4:
            rates={x.attrib['currency']:float(x.attrib['rate']) for x in cube}
            rates['EUR']=1
            if rates['USD']>0:return {k:v/rates['USD'] for k,v in rates.items() if 0<v<1e9}
    except (OSError,ValueError,TypeError,KeyError,StopIteration,ET.ParseError):pass
    return {}

def sane(s,p,ref):
    if s in SPOT or s in TICKERS or len(s)!=6:return True
    if s[:3] not in ref or s[3:] not in ref:return True
    return abs(p*ref[s[:3]]/ref[s[3:]]-1)<.04
