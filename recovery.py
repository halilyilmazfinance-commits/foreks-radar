"""Bounded fallbacks. Never treat cached closes as live quotes."""
from math import isfinite
import time
import market,reserve_feed

def fresh(q,now):
    return bool(q and isfinite(q[1]) and q[1]>0 and 0<=now-q[0]<=300)

def alternate(s,now):
    import feeds_v5 as feeds
    if s in market.SPOT:
        # Inverse midpoint, then an actual closed minute, never a futures proxy.
        inv=feeds.attempt(lambda:feeds.swiss(s[3:]+s[:3]))
        if fresh(inv,time.time()):return (inv[0],1/inv[1],[]),'Swissquote ters parite'
        data=feeds.attempt(lambda:feeds.daily_minutes(s,int(now//86400)*86400))
        closed=[x for x in data or [] if x[0]+60<=now]
        if closed and fresh((closed[-1][0],closed[-1][4]),now):
            return (closed[-1][0],closed[-1][4],[]),'Dukascopy BID M1'
    else:
        compact=reserve_feed.limited(lambda:market._chart(s,'M15','query2',compact=True))
        if compact and fresh(compact,time.time()):return compact,'Yahoo '+market.source(s)+' 5d'
        for tf in ('M1','M5','H1'):
            try:q=market.yahoo(s,tf)
            except (OSError,ValueError,TypeError,IndexError,KeyError):continue
            if fresh(q,time.time()):return (q[0],q[1],[]),'Yahoo '+market.source(s)+' '+tf
    return None,None

def resample(rows,small,big,now):
    groups={}
    for b in rows:
        t=b[0]
        if t+small<=now and t%small==0:
            groups.setdefault(t//big*big,[]).append(b)
    out=[]
    for k,v in sorted(groups.items()):
        if [b[0] for b in v]==list(range(int(k),int(k+big),small)):
            out.extend(market.aggregate(v,big))
    return out

def candles(s,tf,now,quotes,db):
    import feeds_v5
    period=market.SECONDS[tf]
    def usable(b):
        return (len(b)>=100 and now-b[-1][0]<=period*2.2 and
                all(x[0]<y[0] for x,y in zip(b,b[1:])) and
                all(all(map(isfinite,x)) and 0<x[3]<=min(x[1],x[4])<=max(x[1],x[4])<=x[2] and x[5]>=0 for x in b))
    if s in ('XAUUSD','XAGUSD') and s in quotes:
        import metalfeed
        direct=metalfeed.closed(db,s,tf,now,quotes[s][1])
        if usable(direct):return direct[-150:]
        if tf in ('M5','M15','M30'):return []
    try:base=market.closed_bars(s,tf,now,quotes,db.get('hourly'))
    except (KeyError,TypeError,ValueError,IndexError,OSError):base=[]
    if usable(base):return base
    if s in market.SPOT:
        if tf in ('H1','H4'):
            hourly=resample(db.get('spot_m1',{}).get(s,[]),60,period,now)
            sampled=market.aggregate(db.get('samples',{}).get(s,[]),period)
            for extra in (hourly,sampled):
                merged={x[0]:x for x in extra+base if x[0]+period<=now}
                b=sorted(merged.values())[-150:]
                if usable(b):return b
        return base
    if s.endswith('-USD') and s in quotes:
        extra=reserve_feed.crypto_bars(s,tf,now,quotes[s][1])
        if usable(extra):return extra
    if tf=='D1':
        # Rebuild only complete UTC days. Never stretch a bad high/low to fit.
        for key,host in [('D1','query2'),('H1_6M','query1'),('H1_1Y','query2')]:
            try:
                data=market._chart(s,key,host)[2]
                b=([x for x in data if x[0]+86400<=now] if key=='D1'
                   else resample(data,3600,86400,now))[-150:]
                if usable(b):
                    print('Yedek günlük grafik',s,key)
                    return b
            except (OSError,ValueError,TypeError,KeyError,IndexError):continue
    if tf not in ('M15','M30','H1','H4'):return base
    if tf=='M15':
        cached=db.get('fallback_bars',{}).get(s,[])
        b=[x for x in cached if x[0]+period<=now]
        if usable(b):return b
    for lower in {'M15':('M5','M1'),'M30':('M15','M5','M1'),'H1':('M30','M15','M5'),'H4':('H1','M30','M15')}[tf]:
        try:
            data=market.yahoo(s,lower)[2]
            b=resample(data,market.SECONDS.get(lower,60),period,now)[-150:]
            if usable(b):
                print('Yedek grafik',s,tf,lower)
                if tf=='M15' and type(quotes[s]) is tuple:quotes[s]=(*quotes[s][:2],b)
                return b
        except (OSError,ValueError,TypeError,KeyError,IndexError):continue
    return base

def picture(draw,r,bars):
    for count in (len(bars),100):
        try:return draw(r,bars[-count:])
        except (ValueError,IndexError,OSError,KeyError,TypeError,ZeroDivisionError):pass
    from PIL import Image, ImageDraw, ImageFont
    from publish import horizon,stars,number,WARNING
    from io import BytesIO
    for mode in ('line','levels'):
        try:
            img=Image.new('RGB',(1100,740),'#081728')
            pen=ImageDraw.Draw(img)
            font=ImageFont.load_default(size=32)
            pen.text((50,40),f"{r['symbol']}   {'BUY' if r['sign']==1 else 'SELL'}   {r['score']}/100  "+'★'*stars(r['score']),font=font)
            if 'term' in r:pen.text((650,40),horizon(r),font=font)
            digits=r.get('digits',2)
            if 'support' in r and 'resistance' in r:
                pen.text((50,575),'Destek '+number(r['support'],digits)+'       Direnç '+number(r['resistance'],digits),font=font)
            if r.get('delayed'):
                from bist_feed import label
                pen.text((50,620),label(r),font=ImageFont.load_default(size=22))
            pen.text((50,665),WARNING,font=font)
            prices=[x[4] for x in bars[-60:]] if mode=='line' else []
            levels=[r[k] for k in ('entry','tp','sl')]
            lo,hi=min(prices+levels),max(prices+levels)
            def y(p):return 520-400*(p-lo)/(hi-lo)
            if prices:pen.line([(50+13*i,y(p)) for i,p in enumerate(prices)],'#edf7ff',4)
            for p,label,c in zip(levels,['Giriş','TP','SL'],['#ffcc66','#38dfb5','#ff7285']):
                pen.line((50,y(p),830,y(p)),c,2)
                pen.text((850,y(p)-18),label+' '+number(p,digits),fill=c,font=font)
            buf=BytesIO()
            img.save(buf,'PNG')
            return buf.getvalue()
        except (OSError,ValueError,IndexError,ZeroDivisionError):continue
    return None

def spot_archive(db,now):
    """Exact spot symbols only. Reject futures, proxies and old or inconsistent data."""
    import feeds_v5
    from concurrent.futures import ThreadPoolExecutor
    def load(s):
        current=db['samples'].get(s)
        hist=db['hourly'].get(s,[])
        if not current or len(hist)>=150 or not fresh((current[-1][0],current[-1][4]),now):return
        for tf in ('H1','M30','M15'):
            try:
                ts,price,rows=market.yahoo(s,tf)
                if not fresh((ts,price),time.time()) or abs(price/current[-1][4]-1)>.003:continue
                b=resample(rows,market.SECONDS[tf],3600,now)
                if len(b)<100 or now-b[-1][0]>7920 or abs(b[-1][4]/price-1)>.03:continue
                if not all(all(map(isfinite,x)) and 0<x[3]<=min(x[1],x[4])<=max(x[1],x[4])<=x[2] for x in b):continue
                merged={x[0]:x for x in hist+b}
                db['hourly'][s]=sorted(merged.values())[-30000:]
                db.setdefault('backfill',{})[s]='Yahoo '+market.source(s)+' '+tf
                print('Spot geçmişi',s,tf,len(b))
                return
            except (OSError,TypeError,KeyError,IndexError,ValueError):continue
        print('Spot arşivleri yetersiz',s,len(hist))
    if now-db.get('spot_archive_check',0)<3600:return
    db['spot_archive_check']=now
    with ThreadPoolExecutor(2) as pool:list(pool.map(load,('XAUUSD','XAGUSD')))
