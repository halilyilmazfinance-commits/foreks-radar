"""Reference rates, cross checks and closed spot history. No API keys."""
import time,struct,lzma,urllib.request,urllib.parse
from datetime import datetime,timezone
from math import isfinite
from concurrent.futures import ThreadPoolExecutor
import market,quality,recovery,reserve_feed
from strategy import US,TR_STOCK

def attempt(fn):
    for i in range(2):
        try:return fn()
        except (OSError,ValueError,KeyError,TypeError,IndexError,lzma.LZMAError,struct.error):
            if not i:time.sleep(.35)
    return None

def swiss(s):
    raw=market.read('https://forex-data-feed.swissquote.com/public-quotes/bboquotes/instrument/'+s[:3]+'/'+s[3:])
    for item in raw:
        t=item['ts']/1000
        if not 0<=time.time()-t<=300:continue
        for x in item['spreadProfilePrices']:
            bid,ask=x['bid'],x['ask']
            if 0<bid<=ask<bid*1.005:return t,(bid+ask)/2

def quote(s,db):
    spot=s in market.SPOT
    samples=db['samples'].get(s,[])
    # Stage new observations separately until cross-checks have passed.
    q=reserve_feed.limited(lambda:market.spot(s,{}) if spot else market.yahoo(s,'M15'),4.5)
    # Quote freshness and closed candle freshness are independent.
    chart=q[2] if q and not spot else []
    if q and not reserve_feed.valid(q[0],q[1]):q=None
    cross=reserve_feed.limited(lambda:swiss(s)) if spot or (len(s)==6 and not s.endswith('-USD') and s not in market.TICKERS and s not in US+TR_STOCK) else None
    if cross and q and abs(cross[1]/q[1]-1)>(.003 if spot else .0015):
        print('Fiyat uyuşmazlığı',s)
        return
    source='Gold API' if spot else 'Yahoo '+market.source(s)
    if not q:
        if cross:
            q=(*cross,[])
            source='Swissquote'
        else:
            reference=next((b[4] for b in reversed(chart) if 0<=time.time()-b[0]<=1800 and b[4]>0),None)
            q,source=reserve_feed.quote(s,reference=reference)
            if not q:q,source=recovery.alternate(s,time.time())
            if not q:return
        bars=[] if spot else db.get('fallback_bars',{}).get(s,[])
        closed=[b for b in (q[2] or chart) if not spot and b[0]+900<=time.time()]
        if closed and (not bars or closed[-1][0]>=bars[-1][0]):
            bars=closed[-150:]
            db.setdefault('fallback_bars',{})[s]=bars
        q=(*q[:2],bars)
    t,p,bars=q
    if s.endswith('-USD') and (len(bars)<100 or time.time()-bars[-1][0]>=1800):
        bars=reserve_feed.crypto_bars(s,'M15',time.time(),p) or bars
    if spot:
        if samples and t<samples[-1][0]:return
        if samples and t-samples[-1][0]<1200 and abs(p/samples[-1][4]-1)>.012 and not (cross and source!='Swissquote'):return
        bars=samples
        if not bars or t>bars[-1][0]:bars.append([t,p,p,p,p,0])
        db['samples'][s]=bars[-5000:]
    elif bars and source!='Swissquote':
        db.setdefault('fallback_bars',{})[s]=[x for x in bars if x[0]+900<=time.time()][-150:]
    db['providers'][s]=source+(' + Swissquote' if cross and source!='Swissquote' else '')
    return t,p,bars

def daily_minutes(s,start):
    dt=datetime.fromtimestamp(start,timezone.utc)
    url=f'https://datafeed.dukascopy.com/datafeed/{s}/{dt.year}/{dt.month-1:02}/{dt.day:02}/BID_candles_min_1.bi5'
    with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0'}),timeout=6) as response:
        body=response.read(500000)
    data=lzma.LZMADecompressor(memlimit=64*1024*1024).decompress(body,max_length=34561)
    if len(data)>34560:raise ValueError('size')
    out=[]
    for sec,o,c,l,h,v in struct.iter_unpack('>IIIIIf',data):
        if v==0:continue
        if sec>=86400 or sec%60 or not 0<l<=min(o,c)<=max(o,c)<=h:raise ValueError('bar')
        if v>0:out.append([start+sec,o/1000,h/1000,l/1000,c/1000,0])
    return out

def warm(db,now):
    today=int(now//86400)*86400
    jobs=[]
    if now-db.get('history_attempt_v2',0)<4*3600:return
    for s in ('XAUUSD','XAGUSD'):
        hist=db['hourly'].setdefault(s,[])
        if len(hist)>=150 or not db['samples'].get(s):continue
        from collections import Counter
        days=Counter(int(x[0]//86400) for x in hist)
        for i in range(1,13):
            start=today-i*86400
            if datetime.fromtimestamp(start,timezone.utc).weekday()<5 and days[start//86400]<20:
                jobs.append((s,start))
    if jobs:db['history_attempt_v2']=now
    def load(job):
        try:return daily_minutes(*job)
        except Exception:return []
    with ThreadPoolExecutor(4) as pool:
        for (s,start),rows in zip(jobs,pool.map(load,jobs)):
            if not rows or abs(rows[-1][4]/db['samples'][s][-1][4]-1)>.25:continue
            counts={}
            for t,*_ in rows:counts[t//3600]=counts.get(t//3600,0)+1
            hist=db['hourly'][s]
            mins=db.setdefault('spot_m1',{}).setdefault(s,[])
            mins[:]=sorted({b[0]:b for b in mins+rows}.values())[-16000:]
            merged={b[0]:b for b in hist}
            merged.update({b[0]:b for b in market.aggregate(rows,3600) if counts[b[0]//3600]==60})
            hist[:]=sorted(merged.values())[-30000:]
            db.setdefault('backfill',{})[s]='Dukascopy BID'
    print('H1 geçmişi',{s:len(db['hourly'][s]) for s in ('XAUUSD','XAGUSD')})

def change(key,now):
    for host in ('query1','query2'):
        result=reserve_feed.limited(lambda:_change(key,now,host))
        if result is not None:return result

def _change(key,now,host):
    url='https://'+host+'.finance.yahoo.com/v8/finance/chart/'+urllib.parse.quote(key,safe='=')+'?range=5d&interval=15m'
    r=market.read(url)['chart']['result'][0]
    if r['meta']['symbol']!=key:return
    vals=[(t,c) for t,c in zip(r['timestamp'],r['indicators']['quote'][0]['close']) if t+900<=now and c and c>0]
    if len(vals)>=5 and now-vals[-1][0]<=2400 and vals[-1][0]-vals[-5][0]==3600:
        return vals[-1][1]/vals[-5][1]-1

def drivers(s,quotes,cache,now):
    out={}
    def delta(k):
        if k not in cache:cache[k]=attempt(lambda:change(k,now))
        return cache[k]
    def add(name,key,d):
        z=delta(key)
        if z is not None and abs(z)>.0002:out[name]=d*(1 if z>0 else -1)
    if s in ('XAUUSD','XAGUSD','EURUSD'):add('DXY','DX-Y.NYB',-1)
    if s in ('XAUUSD','NASDAQ','EURUSD') or s in US:add('ABD 10Y','^TNX',-1)
    if s=='NASDAQ' or s in US:
        add('VIX','^VIX',-1)
        add('Sektör',{'TSLA':'XLY','AMZN':'XLY','META':'XLC','GOOGL':'XLC','NFLX':'XLC'}.get(s,'XLK'),1)
    if s in TR_STOCK:
        add('BIST 100','XU100.IS',1)
        add('Sektör',('XBANK' if s in ('AKBNK','GARAN') else 'XULAS' if s=='THYAO' else 'XHOLD' if s in ('SAHOL','KCHOL') else 'XTCRT' if s=='BIMAS' else 'XUSIN')+'.IS',1)
    if s=='WTI':add('Brent','BZ=F',1)
    if s=='DAX':add('Avrupa hisseleri','^STOXX50E',1)
    if s=='XAGUSD':add('Bakır','HG=F',1)
    if s.endswith('-USD') and s!='BTC-USD':add('Bitcoin','BTC-USD',1)
    if s in ('GBPUSD','AUDUSD','NZDUSD','USDJPY','USDCAD','USDCHF'):
        add('DXY','DX-Y.NYB',1 if s.startswith('USD') else -1)
    if s=='XAGUSD' and 'XAUUSD' in quotes:
        def series(k):return {x[0]:x[4] for x in quotes[k][2][-18:]}
        a,b=series('XAUUSD'),series('XAGUSD')
        pairs=[a[t]/b[u] for t in sorted(a) for u in b if abs(t-u)<60 and now-t<5400]
        if len(pairs)>=3 and abs(pairs[-1]/pairs[0]-1)>.001:out['Altın/gümüş']=1 if pairs[-1]<pairs[0] else -1
    return out

def refresh_minutes(db,now):
    # Hourly archives cannot supply M5/M15. Require completed, timestamped BID rows.
    today=int(now//86400)*86400
    def load(s):
        if not db['samples'].get(s):return
        previous=db.setdefault('spot_m1',{}).get(s,[])
        rows=[]
        for start in ([today-86400,today] if now-today<15*3600 and not previous else [today]):
            try:
                batch=daily_minutes(s,start)
            except (OSError,ValueError,lzma.LZMAError,struct.error):continue
            rows.extend(x for x in batch if start<=x[0]<start+86400 and x[0]+60<=now)
        if not rows or abs(rows[-1][4]/db['samples'][s][-1][4]-1)>.03:
            print('M1 güncellenemedi',s)
            return
        merged={x[0]:x for x in previous+rows}
        db['spot_m1'][s]=sorted(merged.values())[-16000:]
    with ThreadPoolExecutor(2) as pool:list(pool.map(load,('XAUUSD','XAGUSD')))
