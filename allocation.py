"""Daily TSİ product budgets. Unused places never move to another market."""
import csv, re, urllib.request, json
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from itertools import zip_longest
from strategy import day,US,TR_STOCK,OTHER,MAIN,CORE
import news

LIMITS={'XAUUSD':3,'XAGUSD':2,'WTI':1,'FX':3,'NASDAQ':1,'DAX':1,
        'Nasdaq30':2,'BIST100':4,'Crypto25':1,'Other':2}
MAJORS=set('EURUSD GBPJPY GBPUSD USDJPY USDCHF USDCAD AUDUSD NZDUSD EURJPY EURGBP'.split())
BASE=set(CORE+MAIN+OTHER)
assert sum(LIMITS.values())==20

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

def available(records,s,now,lists):
    k=category(s)
    if not k or (k in SIZES and s not in lists.get(k,())):return False
    if counts(records,now)[k]>=LIMITS[k]:return False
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

def coins():
    try:
        data=json.loads(get('https://api.coingecko.com/api/v3/coins/markets?vs_currency=usd&order=market_cap_desc&per_page=25&page=1'))
        if [r['market_cap_rank'] for r in data]!=list(range(1,26)):raise ValueError()
    except (OSError,ValueError,TypeError,KeyError):
        data=json.loads(get('https://api.coinlore.net/api/tickers/?start=0&limit=25'))['data']
        if [int(r['rank']) for r in data]!=list(range(1,26)):raise ValueError()
    return [r['symbol'].upper()+'-USD' for r in data]

SIZES={'BIST100':100,'Nasdaq30':30,'Crypto25':25}
def refresh(db,now):
    cache=db.setdefault('rankings',{})
    def load(pair):
        k,func=pair
        old=cache.get(k,{})
        age=now-old.get('time',-1e12)
        if 0<=age<21600 and day(old['time'])==day(now):return k,old['items']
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

def rotate(core,lists,cycle,wide=False):
    def batch(seq,n):
        if not seq:return []
        start=(cycle*n)%len(seq)
        return (seq[start:]+seq[:start])[:n]
    basic=list(dict.fromkeys(s for s in core+MAIN+OTHER if s in BASE and s not in ('NASDAQ','DAX')))
    coins=[s for s in lists['Crypto25'] if re.fullmatch('[A-Z0-9]{2,10}-USD',s)
           and s not in ('USDT-USD','USDC-USD','USDS-USD','DAI-USD','USDE-USD','RLUSD-USD')]
    offset=cycle%len(basic)
    groups=[basic[offset:]+basic[:offset],batch(lists['BIST100'],100 if wide else 16),
            batch(lists['Nasdaq30'],30 if wide else 10),batch(coins,25 if wide else 5)]
    return ['NASDAQ','DAX']+[s for row in zip_longest(*groups) for s in row if s]
