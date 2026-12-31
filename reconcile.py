"""Revisit unresolved published signals without changing the signal generator."""
from math import isfinite
import time


def index_bars(rows, width, until):
    bars = {}
    for row in rows:
        t, o, h, l, c, _ = row
        if t % width or t + width > until:
            continue
        if not all(map(isfinite, (o,h,l,c))) or not 0 < l <= min(o,c) <= max(o,c) <= h:
            continue
        if t in bars and (bars[t] is None or bars[t][1:5] != row[1:5]):
            bars[t] = None
        else:
            bars[t] = row
    return bars


def replay(record, frames, until, sessions):
    """A wider candle can exclude touches, but cannot order two touches."""
    r = record.copy()
    s = r['symbol']
    cursor = r.get('gap_at') or r['cursor']
    end = r['end']
    if cursor < (r.get('activated') or r['start']) or cursor >= end:
        return
    for name in ('closed','result','gap','gap_at','net_r','hit','stop_time','stop_exec','opening_price'):
        r.pop(name,None)
    r['cursor'] = cursor
    low,high = sorted((r['tp'],r['sl']))
    widths = sorted(frames)
    used = set()
    while cursor < end:
        pair = sessions.session(s,cursor)
        if not pair:
            nxt = sessions.next_open(s,cursor)
            if not nxt or nxt > until or not sessions.reopening(s,cursor,nxt,60):
                break
            cursor = nxt
            pair = sessions.session(s,cursor)
            if cursor >= end:
                # Keep the normal rule for a maturity during a market closure.
                bar = frames.get(60,{}).get(cursor)
                if not bar:
                    break
                price = bar[1]
                r['closed'] = cursor
                if low < price < high:
                    r['result'] = 'Süre doldu'
                elif r['sign']*(price-r['tp']) >= 0:
                    r.update(result='TP',hit=cursor,opening_price=price)
                else:
                    r.update(result='SL',stop_time=cursor,stop_exec=price)
                used.add(60)
                break
        for width in widths:
            t = int(cursor//width)*width
            bar = frames[width].get(t)
            if bar and pair and t >= pair[0] and t+width <= pair[1]:
                break
        else:
            break
        _,o,h,l,c,_ = bar
        left,right = l <= low,h >= high
        if left or right:
            # Never count a touch before entry or after expiry. Only a true
            # opening print may establish priority in a double-touch candle.
            if t < cursor or (low < o < high and (t+width > end or (left and right))):
                break
            if width > 60:
                # Reject inconsistent or conflicting finer observations.
                if any(x and (x[2]>h or x[3]<l) for w in widths if w<width
                       for k in range(t,t+width,w) if (x:=frames[w].get(k))):
                    break
            at_open = o <= low or o >= high
            upper = o >= high if at_open else right
            r['closed'] = t if at_open else t+width
            r['proof_width'] = width
            if upper == (r['sign']==1):
                r.update(result='TP',hit=t)
                if at_open:r['opening_price']=o
            else:
                r.update(result='SL',stop_time=t,stop_exec=o if at_open else r['sl'])
            used.add(width)
            break
        # A neutral envelope is safe even when the gap begins mid-candle.
        if any(x and (x[2]>=high or x[3]<=low) for w in widths if w<width
               for k in range(t,t+width,w) if (x:=frames[w].get(k))):
            break
        used.add(width)
        cursor = min(t+width,end)
        r['cursor'] = cursor
        if t+width <= end:
            r.update(last_price=c,last_time=t+width)
        if cursor == end:
            r.update(result='Süre doldu',closed=end)
            if end-r.get('last_time',0)>60:r.pop('last_price',None)
            break
    if not used:
        return
    r['proof_frames'] = sorted(used)
    r['verified_at'] = until
    if not r.get('result') and (until-r['cursor']>=max(120,max(used)) or until>=end):
        r.update(result='Belirsiz',gap=True,gap_at=r['cursor'],closed=record['closed'])
    return r


def check(db, now, market, sessions, bist_feed, v6, history):
    pending = [r for r in db['records'] if r.get('result')=='Belirsiz'
               and not r.get('shadow') and type(r.get('message')) is int
               and r['message']>0 and now>=r.get('check_after',0)]
    cache = {}
    deadline = time.monotonic()+16
    for r in sorted(pending,key=lambda x:x.get('check_after',0))[:12]:
        if time.monotonic()>=deadline:
            break
        r['check_after'] = now + (300 if now-r['closed']<86400 else 1800)
        s = r['symbol']
        until = now-(900 if r.get('delayed') else 0)
        key = (s, bool(r.get('delayed')))
        if key not in cache:
            frames = {}
            token = market.budget.set(deadline)
            try:
                if s in market.SPOT:
                    minute = db.get('spot_m1',{}).get(s,[]) + (history.get(s) or [])
                    if not minute or minute[0][0]>r['cursor']:
                        start = r['cursor']
                        minute = (v6.spot_history(s,start,min(until,start+4*86400)) or [])+minute
                    frames[60] = index_bars(minute,60,until)
                else:
                    for width,tf in ((60,'M1'),(300,'M5'),(900,'M15'),(3600,'H1')):
                        bars = history.get(s) if width==60 else None
                        if not bars:
                            try:bars = market.yahoo(s,tf)[2]
                            except (ValueError,KeyError,TypeError,IndexError,OSError):bars=[]
                        frames[width] = index_bars(bars,width,until)
                        if width==900:
                            for t,b in index_bars(db.get('fallback_bars',{}).get(s,[]),width,until).items():
                                frames[width].setdefault(t,b)
                cache[key] = frames
            except Exception as exc:
                print('Geçmiş veri alınamadı',type(exc).__name__)
                continue
            finally:
                market.budget.reset(token)
        try:
            candidate = r.copy()
            if r.get('delayed') and not r.get('activated'):
                minute = [x for _,x in sorted(cache[key][60].items()) if x]
                if not minute:continue
                state = bist_feed.activate(candidate,minute,until)
                if state=='Giriş gerçekleşmedi' and candidate['cursor'] >= candidate['end']-60:
                    candidate.update(result=state,closed=candidate['end'])
                    yield r,candidate
                    continue
                if state or not candidate.get('activated'):continue
            result = replay(candidate,cache[key],until,sessions)
            if result:yield r,result
        except Exception as exc:
            print('Geçmiş kontrolü',type(exc).__name__)
