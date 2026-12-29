"""Deterministic research rules. No order submission."""
from statistics import mean, median
from datetime import datetime, timezone, timedelta
from math import isfinite
from calendar import monthrange

TR = timezone(timedelta(hours=3))
# label, timeframe, seconds per candle, expiry, daily limit
TERMS = {
    'Kısa': ('M15', 900, 12*3600, 20),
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

def allowed(records, symbol, term, now):
    today = [r for r in records if day(r['start']) == day(now)]
    group=LONG if term in LONG else {term}
    if len(today) >= 20 or sum(r['term'] in group for r in today) >= TERMS[term][3]:
        return False
    if any(now-r['start'] < 1200 for r in records):
        return False
    if any(r['symbol']==symbol and (not r.get('result') or now-r['start'] < 7200)
           for r in records):
        return False
    return sum(r['symbol']==symbol for r in today) < (4 if symbol in CORE else 2)

def priority(s, records, now):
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

def levels(entry, spread, setup, step, digits, profit, minimum=0):
    """Prefer $500. Fall back to volatility bands where one lot is incompatible."""
    atr, d = setup['atr'],setup['sign']
    gap = d*(entry-setup['level'])
    if not 0 < gap < 1.2*atr or not 0 <= spread < .16*atr or step<=0:
        return
    low = max(1.25*atr,gap+.35*atr,minimum+spread)
    if low>4*atr:
        return
    def price(dist):
        return round(round((entry+d*dist)/step)*step,digits)
    base = profit(price(atr))
    if not base or base<=0:
        return
    dist = max(low,min(4*atr,500*atr/base))
    tp,sl = price(dist),price(-dist)
    if min(tp,sl)<=0 or min(abs(entry-tp),abs(entry-sl)) <= minimum+spread:
        return
    gain, loss = profit(tp), profit(sl)
    if not gain or not loss or not (gain>0>loss and .90<=gain/-loss<=1.12):
        return
    return dict(entry=entry,tp=tp,sl=sl,gain=gain,loss=loss,digits=digits)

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
