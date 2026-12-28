import time, calendar, re, html
from concurrent.futures import ThreadPoolExecutor
from strategy import US,TR_STOCK

FEEDS = {
    'NTV':'https://www.ntv.com.tr/ekonomi.rss',
    'TRT Haber':'https://www.trthaber.com/ekonomi_articles.rss',
    'AA':'https://www.aa.com.tr/tr/rss/default?cat=ekonomi',
    'Fed':'https://www.federalreserve.gov/feeds/press_monetary.xml',
    'ECB':'https://www.ecb.europa.eu/rss/press.html',
    'EIA':'https://www.eia.gov/rss/todayinenergy.xml',
    'Bloomberg HT':'https://www.bloomberght.com/rss',
    'CNBC':'https://www.cnbc.com/id/100003114/device/rss/rss.html',
    'Dünya':'https://www.dunya.com/rss',
    'MarketWatch':'https://feeds.content.dowjones.io/public/rss/topstories'
}
KEYS = {'XAUUSD':'altın|gold','XAGUSD':'gümüş|silver','COCOA':'kakao|cocoa',
        'XPDUSD':'paladyum|palladium','XPTUSD':'platin|platinum','COPPER':'bakır|copper',
        'NATGAS':'natural gas|doğal gaz|doğalgaz','COFFEE':'kahve|coffee',
        'WTI':'oil|opec|petrol','BRENT':'oil|opec|petrol','DAX':'almanya|german|ecb',
        'NASDAQ':'nasdaq|technology stocks','SP500':'s&p 500'}
KEYS.update(zip(US,['apple','microsoft','nvidia','amazon','tesla','amd','meta platforms',
                    'google|alphabet','netflix','broadcom']))
KEYS.update(zip(TR_STOCK,['türk hava yolları|thy','aselsan','tüpraş','bim','akbank',
                          'garanti bbva','koç holding','şişecam','erdemir','sabancı holding']))
FX={'USD':'fed|fomc|dolar|dollar|tarım dışı|nonfarm','EUR':'ecb|euro|avro',
    'JPY':'yen|boj','ZAR':'rand|sarb','TRY':'tcmb|lira','GBP':'sterlin|boe',
    'AUD':'rba','NZD':'rbnz','CAD':'bank of canada','CHF':'snb'}

def fetch(item):
    import feedparser,httpx
    name,url=item
    try:
        res=httpx.get(url,timeout=7,follow_redirects=True)
        res.raise_for_status()
        data=feedparser.parse(res.content[:2500000])
        out=[]
        for e in data.entries[:80]:
            date=e.get('published_parsed') or e.get('updated_parsed')
            if not date or not e.get('link','').startswith('https://'):
                continue
            t=calendar.timegm(date)
            title=' '.join(html.unescape(re.sub('<[^>]+>','',e.get('title',''))).split())
            if title and 0<=time.time()-t<=86400:
                out.append((t,name,title,e.link))
        return out
    except Exception as exc:
        print(name,type(exc).__name__)
        return []

def scan():
    with ThreadPoolExecutor(10) as pool:
        return sorted([e for batch in pool.map(fetch,FEEDS.items()) for e in batch],reverse=True)

def context(s,items,now):
    if len({i[1] for i in items if 0<=now-i[0]<86400})<2:
        return None
    terms=[s,KEYS.get(s,s)]
    if s not in KEYS or s in ('XAUUSD','XAGUSD'):
        terms.extend(FX[k] for k in FX if k in s)
    if s in TR_STOCK:
        terms.append('bist|tcmb')
    if s in US or s=='NASDAQ':
        terms.append('fed|fomc')
    pattern=r'\b(?:'+'|'.join(terms)+r')\b'
    selected=None
    for t,name,title,url in items:
        if not 0<=now-t<86400 or not re.search(pattern,title,re.I):
            continue
        if now-t<1800 and re.search('faiz|rate decision|fomc|cpi|tüfe|nonfarm|earnings|bilanço|saldırı|attack',title,re.I):
            return None
        if selected:
            continue
        if re.search('faiz|interest rate|fomc|fed|ecb|tcmb',title,re.I):
            note='Faiz beklentilerindeki değişim oynaklığı artırabilir.'
        elif re.search('inventory|stocks of crude|stok|opec',title,re.I):
            note='Arz beklentilerindeki değişim fiyatı etkileyebilir.'
        elif re.search('earnings|bilanço|kâr',title,re.I):
            note='Şirket sonuçları fiyat boşluğu riskini artırabilir.'
        else:
            note='Haberin yön etkisi teyit edilmedi.'
        selected=f'{name} · {title[:145]}\n{note}\n{url[:350]}'
    return selected or ''
