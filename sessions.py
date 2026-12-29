"""Reference sessions in UTC. Trading dates can begin the previous evening."""
from datetime import datetime, timedelta, time, timezone
from functools import lru_cache
from zoneinfo import ZoneInfo
from math import isfinite
import exchange_calendars as xc
from strategy import US, TR_STOCK, TR
from market import SPOT, TICKERS

NY = ZoneInfo('America/New_York')
DAY = timedelta(days=1)

def venue(s):
    if s.endswith('-USD'):return '24/7'
    if s in US or s in ('NASDAQ','SP500'): return 'XNYS'
    if s in TR_STOCK: return 'XIST'
    if s == 'DAX': return 'XETR'
    if s in ('COFFEE','COCOA','BRENT'): return s
    return 'CMES' if s in SPOT or s in TICKERS else 'FX'

@lru_cache(maxsize=2048)
def window(name, date):
    if name=='24/7':
        t=datetime.combine(date,time(),timezone.utc).timestamp()
        return t,t+86400
    if date.weekday() >= 5: return
    def ny(h,m=0,previous=False):
        return datetime.combine(date-DAY if previous else date,time(h,m),NY).timestamp()
    if name == 'FX':
        if (date.month,date.day) in ((1,1),(12,25)): return
        return ny(17,previous=True),ny(17)
    code = 'IEPA' if name in ('COFFEE','COCOA','BRENT') else name
    cal = xc.get_calendar(code)
    key = date.isoformat()
    if key not in cal.schedule.index: return
    row = cal.schedule.loc[key]
    a,b = row.open.timestamp(),row.close.timestamp()
    if name == 'COFFEE': return max(a,ny(4,15)),min(b,ny(13,30))
    if name == 'COCOA': return max(a,ny(4,45)),min(b,ny(13,30))
    if name == 'BRENT': return a,min(b,ny(17))
    return a,b

def session(s,t):
    d = datetime.fromtimestamp(t,timezone.utc).date()
    for date in (d,d+DAY):
        pair = window(venue(s),date)
        if pair and pair[0] <= t < pair[1]: return pair

def ready(s,q,now):
    if not q:return False
    if s.endswith('-USD'):return 0<=now-q[0]<=300 and isfinite(q[1]) and q[1]>0
    if datetime.fromtimestamp(now,TR).weekday() >= 5: return False
    t,p,_ = q
    if not (0 <= now-t <= 300 and isfinite(p) and p > 0): return False
    pair = session(s,now)
    return bool(pair and t >= pair[0] and datetime.fromtimestamp(t,TR).weekday()<5)

def next_open(s,t):
    d = datetime.fromtimestamp(t,timezone.utc).date()
    for i in range(15):
        pair = window(venue(s),d+i*DAY)
        if pair and pair[0] > t: return pair[0]

def reopening(s,cursor,t,period):
    # Require coverage up to the close and the very next open, never skip a session.
    pair = session(s,cursor-.01) or session(s,cursor)
    if not pair or cursor < pair[1]-(0 if period else 2700): return False
    start = next_open(s,pair[1]-.01)
    return bool(start and start > pair[1] and 0 <= t-start <= (0 if period else 2700))
