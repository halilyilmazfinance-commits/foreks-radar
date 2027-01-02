"""Deterministic research rules. No order submission."""
from statistics import mean, median
from datetime import datetime, timezone, timedelta
from math import isfinite
from calendar import monthrange

TR = timezone(timedelta(hours=3))
# label, timeframe, seconds per candle, expiry, daily limit
TERMS = {
    'Kısa': ('M15', 900, 12*3600, 23),
    'Orta': ('H4', 14400, 5*86400, 5),
    'Uzun': ('D1', 86400, 28*86400, 2),
    '3 ay': ('W1', 7*86400, None, 2),
    '6 ay': ('MN1', 31*86400, None, 2)
}
CORE = 'XAUUSD XAGUSD WTI EURUSD'.split()
MAIN = 'USDJPY NASDAQ DAX BRENT NATGAS'.split()
US = 'AAPL MSFT NVDA AMZN TSLA AMD META GOOGL NFLX AVGO'.split()
TR_STOCK = 'THYAO ASELS TUPRS BIMAS AKBNK GARAN KCHOL SISE EREGL SAHOL'.split()
OTHER = 'COCOA XPDUSD USDZAR XPTUSD COPPER COFFEE GBPUSD USDCHF USDCAD AUDUSD NZDUSD EURJPY GBPJPY USDTRY EURGBP SP500'.split()
SYMBOLS = CORE + MAIN + US + TR_STOCK + OTHER

LONG = {'Uzun','3 ay','6 ay'}

def deadline(term,start):
    if TERMS[term][2] is not None:
        return start+TERMS[term][2]
    local=datetime.fromtimestamp(start,TR)
    years,m=divmod(local.month-1+int(term.split()[0]),12)
    year=local.year+years
    last=monthrange(year,m+1)[1]
    return local.replace(year=year,month=m+1,day=min(local.day,last)).timestamp()

def day(t):
    return datetime.fromtimestamp(t, TR).date()

def daily_limit(now):
    return 10 if day(now).weekday()>=5 else 23

def allowed(records, symbol, term, now):
    today = [r for r in records if day(r['start']) == day(now)]
    group=LONG if term in LONG else {term}
    if len(today) >= daily_limit(now) or sum(r['term'] in group for r in today) >= TERMS[term][3]:
        return False
    if any(now-r['start'] < 1200 for r in records):
        return False
    # A completed take profit can re-arm after one hour, never while still open.
    if any(r['symbol']==symbol and (not r.get('result') or now-r['start'] < (3600 if r.get('result')=='TP' else 7200)
           or now-r.get('closed',r['start'])<1200)
           for r in records):
        return False
    return sum(r['symbol']==symbol for r in today) < (4 if symbol in CORE else 2)

def priority(s, records, now):
    if s.endswith('-USD'):return 0
    group = next(g for g in (CORE, MAIN, US, TR_STOCK, OTHER) if s in g)
    today = [r['symbol'] for r in records if day(r['start'])==day(now)]
    return (9 if s in CORE else 4 if s in MAIN else 0) + 6*int(
        not set(today).intersection(group)) - 4*today.count(s)

def ema(series, n):
    line = [series[0]]
    for x in series[1:]:
        line.append(line[-1]+2*(x-line[-1])/(n+1))
    return line

def analyse(bars):
    # Each row contains timestamp, open, high, low, close, tick volume.
    if len(bars)<100 or any(not all(map(isfinite,b)) or
        not 0 < b[3] <= min(b[1],b[4]) <= max(b[1],b[4]) <= b[2] for b in bars):
        return
    c = [b[4] for b in bars]
    fast, slow = ema(c,20), ema(c,50)
    sign = 1 if fast[-1]>slow[-1] else -1
    if min(sign*(c[-1]-fast[-1]), sign*(slow[-1]-slow[-6])) <= 0:
        return
    prev = bars[-21:-1]
    lo, hi = min(b[3] for b in prev), max(b[2] for b in prev)
    level = hi if sign>0 else lo
    atr = mean(max(b[2],p)-min(b[3],p) for b,p in zip(bars[-14:],c[-15:-1]))
    if not atr or not 0 < sign*(c[-1]-level) < .85*atr:
        return
    diff = [x-y for x,y in zip(c[-14:],c[-15:-1])]
    rsi = 100*sum(max(x,0) for x in diff)/(sum(map(abs,diff)) or 1)
    strength = rsi if sign>0 else 100-rsi
    vol = bars[-1][5]/max(1,median(b[5] for b in prev)) if any(b[5] for b in prev) else 1.0
    if not 53 <= strength <= 78 or vol < .85 or sign*(c[-1]-bars[-1][1]) < .2*atr:
        return
    return dict(sign=sign, atr=atr, rsi=rsi, level=level, vol=vol,
                score=min(2,vol)*3 + min(2,abs(fast[-1]-slow[-1])/atr)*3)

USD_TARGET=500

def fixed_plan(entry,sign,digits,unit,fx):
    """One reference lot, USD conversion frozen at selection, whole price steps only."""
    from decimal import Decimal,ROUND_HALF_UP
    if sign not in (1,-1) or not 0<=digits<=10:return
    if not all(isfinite(x) and x>0 for x in (entry,unit,fx)):return
    step=Decimal(1).scaleb(-digits)
    price=Decimal(str(entry)).quantize(step,rounding=ROUND_HALF_UP)
    tick_usd=Decimal(str(unit))*Decimal(str(fx))*step
    # FX inversions such as 1/150 may have a tiny floating point residual.
    steps=int((Decimal(USD_TARGET)+Decimal('0.000000001'))//tick_usd)
    if steps<1:return
    offset=steps*step*sign
    target,stop=price+offset,price-offset
    if min(target,stop)<=0:return
    gain=float((steps*tick_usd).quantize(Decimal('0.00000001'),rounding=ROUND_HALF_UP))
    if not 0<gain<=USD_TARGET:return
    return dict(entry=float(price),tp=float(target),sl=float(stop),gain=gain,loss=-gain,digits=digits)

def levels(entry,spread,setup,digits,unit,fx,minimum=0):
    atr,d=setup['atr'],setup['sign']
    plan=fixed_plan(entry,d,digits,unit,fx)
    if not plan:return
    gap=d*(plan['entry']-setup['level'])
    if not 0<gap<1.2*atr or not 0<=spread<.16*atr:return
    if abs(plan['entry']-plan['sl'])<=minimum+spread:return
    return plan

def verify_plan(r):
    if r.get('bist_sized'):
        from bist_feed import verify
        return verify(r)
    expected=fixed_plan(r['entry'],r['sign'],r['digits'],r['unit'],r['fx'])
    return bool(expected and all(r.get(k)==v for k,v in expected.items()))

def resolve(r,ticks):
    # Reject prior quotes, including the tick used to form the signal.
    for t,bid,ask in ticks:
        if t<=r['cursor'] or t>r['end']*1000 or not 0<bid<=ask:
            continue
        d=r['sign']
        p=bid if d==1 else ask
        if d*(p-r['tp'])>=0:
            return 'TP',p,t
        if d*(p-r['sl'])<=0:
            return 'SL',p,t
