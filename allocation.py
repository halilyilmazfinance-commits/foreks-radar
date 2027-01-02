"""Daily TSİ product budgets. Crypto25 remains the storage key for historical reports."""
import csv, re, urllib.request, json
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from itertools import zip_longest
from strategy import day,US,TR_STOCK,OTHER,MAIN,CORE
import news

LIMITS={'XAUUSD':3,'XAGUSD':2,'WTI':1,'FX':3,'NASDAQ':1,'DAX':1,
        'Nasdaq30':2,'BIST100':4,'Crypto25':4,'Other':2}
MAJORS=set('EURUSD GBPJPY GBPUSD USDJPY USDCHF USDCAD AUDUSD NZDUSD EURJPY EURGBP'.split())
BASE=set(CORE+MAIN+OTHER)
assert sum(LIMITS.values())==23

def category(s):
    if s in CORE+MAIN and s in LIMITS:return s
    if s in MAJORS:return 'FX'
    if s in US:return 'Nasdaq30'
    if s in TR_STOCK:return 'BIST100'
    if s.endswith('-USD'):return 'Crypto25'
    if s in BASE:return 'Other'

def counts(records,now):
    return Counter(r.get('category') or category(r['symbol']) for r in records
                   if not r.get('shadow') and day(r['start'])==day(now))

def limits(now):
    if day(now).weekday()<5:return LIMITS
    return {k:10 if k=='Crypto25' else 0 for k in LIMITS}

STABLE={'USDT','USDC','USDS','DAI','USDE','RLUSD','USD1','PYUSD','FDUSD','USDD',
        'TUSD','BUSD','GUSD','USDP','USDF','USDT0','USDC.E','USDB','SUSDE','SUSDS',
        'USDG','USDA','USDX','USYC','USDF0','EURC','USDCX','USD0','USDD2','BUIDL'}

def score_floor(symbol,now,base):
    return max(80,base) if symbol.endswith('-USD') and day(now).weekday()>=5 else base

def tradable(s):
    return bool(re.fullmatch('[A-Z0-9]{1,16}-USD',s)) and s[:-4] not in STABLE

def prioritize(rows,lists):
    # Input is score-sorted. Only permute crypto slots, keeping scores intact.
    tiers={s:0 if i<5 else 1 if i<15 else 2 for i,s in enumerate(lists['Crypto25'])}
    result=list(rows)
    slots=[i for i,row in enumerate(result) if row[1]['symbol'] in tiers]
    coins=sorted((result[i] for i in slots),key=lambda row:tiers[row[1]['symbol']])
    for i,row in zip(slots,coins):result[i]=row
    return result

def available(records,s,now,lists):
    k=category(s)
    if not k or (k in SIZES and s not in lists.get(k,())):return False
    if k=='Crypto25' and not tradable(s):return False
    if counts(records,now)[k]>=limits(now)[k]:return False
    if k in ('Nasdaq30','BIST100','Other','FX'):
        return not any(r['symbol']==s and day(r['start'])==day(now) and not r.get('shadow') for r in records)
    return True

def get(url):
    with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'ForeksRadar/1.0'}),timeout=7) as f:
        return f.read(6000000)

def bist():
    data=get('https://www.borsaistanbul.com/datum/hisse_endeks_ds.csv').decode('latin1')
    rows=[r for r in csv.reader(data.splitlines(),delimiter=';') if len(r)>=6 and r[2]=='XU100']
    dates={datetime.strptime(r[5].strip(),'%d/%m/%Y').date() for r in rows}
    if len(dates)!=1 or not -4<=(day(datetime.now().timestamp())-dates.pop()).days<=7:raise ValueError('date')
    return [r[0].split('.')[0] for r in rows]

def nasdaq():
    data=get('https://www.tradingview.com/markets/stocks-usa/market-movers-large-cap/').decode()
    return list(dict.fromkeys(re.findall(r'<tr [^>]*data-rowkey="NASDAQ:([A-Z]{1,6})"',data)))[:30]

def ranked_symbols(data,key):
    if [int(r[key]) for r in data]!=list(range(1,51)):raise ValueError('rank')
    rows=[r['symbol'].upper()+'-USD' for r in data]
    if len(set(rows))!=50 or any(not re.fullmatch(r'[A-Z0-9_]{1,16}-USD',s) for s in rows):
        raise ValueError('symbols')
    return rows

def coins():
    try:
        data=json.loads(get('https://api.coingecko.com/api/v3/coins/markets?vs_currency=usd&order=market_cap_desc&per_page=50&page=1'))
        return ranked_symbols(data,'market_cap_rank')
    except (OSError,ValueError,TypeError,KeyError):
        try:
            data=json.loads(get('https://api.coinlore.net/api/tickers/?start=0&limit=50'))['data']
            return ranked_symbols(data,'rank')
        except (OSError,ValueError,TypeError,KeyError):
            data=json.loads(get('https://api.coinpaprika.com/v1/tickers?quotes=USD'))
            return ranked_symbols(data[:50],'rank')

SIZES={'BIST100':100,'Nasdaq30':30,'Crypto25':50}
def refresh(db,now):
    cache=db.setdefault('rankings',{})
    def load(pair):
        k,func=pair
        old=cache.get(k,{})
        age=now-old.get('time',-1e12)
        if len(old.get("items",()))==SIZES[k] and 0<=age<21600 and day(old['time'])==day(now):return k,old['items']
        try:
            rows=func()
            pattern=r'[A-Z0-9_]{1,16}-USD' if k=='Crypto25' else r'[A-Z0-9]{1,6}'
            if len(rows)!=SIZES[k] or len(set(rows))!=len(rows) or any(not re.fullmatch(pattern,s) or s in BASE for s in rows):
                raise ValueError('membership')
            cache[k]={'time':now,'items':rows}
            return k,rows
        except Exception as exc:
            print('Liste yenilenemedi',k,type(exc).__name__)
            return k,old['items'] if 0<=age<86400 else []
    with ThreadPoolExecutor(3) as pool:
        lists=dict(pool.map(load,[('BIST100',bist),('Nasdaq30',nasdaq),('Crypto25',coins)]))
    # Keep historical membership for following open positions, never for new entries.
    for key,seq in [('BIST100',TR_STOCK),('Nasdaq30',US)]:
        old=db.setdefault('known_'+key,[])
        old[:]=list(dict.fromkeys(old+lists[key]))
        for s in old:
            if s not in seq:seq.append(s)
            news.KEYS.setdefault(s,s)
    print('Güncel listeler',{k:len(v) for k,v in lists.items()})
    return lists

def rotate(core,lists,cycle,wide=False,weekend=False):
    def batch(seq,n):
        if not seq:return []
        start=(cycle*n)%len(seq)
        return (seq[start:]+seq[:start])[:n]
    basic=list(dict.fromkeys(s for s in core+MAIN+OTHER if s in BASE and s not in ('NASDAQ','DAX')))
    ranked=lists['Crypto25']
    top,mid,rest=([s for s in group if tradable(s)] for group in
                  (ranked[:5],ranked[5:15],ranked[15:50]))
    coins=top+batch(mid,10 if wide or weekend else 5)+batch(rest,35 if wide else 10 if weekend else 5)
    offset=cycle%len(basic)
    groups=[basic[offset:]+basic[:offset],batch(lists['BIST100'],100 if wide else 16),
            batch(lists['Nasdaq30'],30 if wide else 10),coins]
    return ['NASDAQ','DAX']+[s for row in zip_longest(*groups) for s in row if s]
