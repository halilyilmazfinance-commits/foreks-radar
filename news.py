import time, calendar, re, html
from concurrent.futures import ThreadPoolExecutor
from strategy import US,TR_STOCK
from sources import feeds,indexed,domain,SITES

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
        try:
            res=httpx.get(url,timeout=6,follow_redirects=True)
            res.raise_for_status()
            content=res.content[:2500000]
        except (ImportError,httpx.ConnectError,httpx.ConnectTimeout):
            import urllib.request
            with urllib.request.urlopen(url,timeout=5) as response:content=response.read(2500000)
        data=feedparser.parse(content)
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

CATALOG=feeds(FEEDS)
PUBLISHER={name:domain(url) for name,url in CATALOG}
def publisher(name):
    host=PUBLISHER.get(name,name)
    return next((d for d in ('federalreserve.gov','bls.gov','aa.com.tr','bbc.co.uk','cointelegraph.com','cnbc.com','dowjones.io') if host.endswith(d)),host)

def scan(cycle=0):
    priority={'federalreserve.gov','bls.gov','tcmb.gov.tr','eia.gov','ecb.europa.eu','bloomberght.com','trthaber.com','dunya.com','oilprice.com','foreks.com','cnbce.com'}
    batch=[item for i,item in enumerate(CATALOG) if publisher(item[0]) in priority or i%4==cycle%4]
    batch.extend((site,indexed(site)) for i,site in enumerate(SITES) if i%6==cycle%6)
    print('Haber akışları',len(batch),'/',len(CATALOG)+len(SITES))

    with ThreadPoolExecutor(10) as pool:
        items=sorted([e for found in pool.map(fetch,batch) for e in found],reverse=True)
        # Try a domain-scoped RSS index for missing priority publishers.
        active={publisher(x[1]) for x in items}
        missing=sorted({publisher(n) for n,url in batch if publisher(n) in priority}-active)
        extra=[(site,indexed(site)) for site in missing if (site,indexed(site)) not in batch]
        items.extend(e for found in pool.map(fetch,extra) for e in found)
        # Rotate to other batches only when the first pass lacks two publishers.
        for offset in (1,2,3):
            if len({publisher(x[1]) for x in items})>=2:break
            other=[it for i,it in enumerate(CATALOG) if i%4==(cycle+offset)%4 and it not in batch]
            other.extend((site,indexed(site)) for i,site in enumerate(SITES) if i%6==(cycle+offset)%6)
            items.extend(e for found in pool.map(fetch,other) for e in found)
    unique={}
    for row in sorted(items,reverse=True):
        key=re.sub(r'[^a-z0-9çğıöşü]+','',row[2].lower())[:100]
        if key:unique.setdefault(key,row)
    return list(unique.values())

def context(s,items,now):
    if len({publisher(i[1]) for i in items if 0<=now-i[0]<86400})<2:
        return None
    terms=[s,KEYS.get(s,s)]
    if 'USD' in s or s in US+['NASDAQ','SP500']:
        terms.append('abd (?:enflasyon|tüfe|istihdam)|us cpi|nonfarm payrolls|pce|powell|fomc')
    if s in ('WTI','BRENT','NATGAS'):
        terms.append('ham petrol|crude|eia|opec|hürmüz|hormuz')
    if s in TR_STOCK:terms.append('borsa istanbul|bist 100|politika faizi')
    if s not in KEYS or s in ('XAUUSD','XAGUSD'):
        terms.extend(FX[k] for k in FX if k in s)
    if s in TR_STOCK:
        terms.append('bist|tcmb')
    if s in US or s=='NASDAQ':
        terms.append('fed|fomc')
    pattern=r'\b(?:'+'|'.join(terms)+r')\b'
    selected=None
    best=-1
    for t,name,title,url in items:
        if not 0<=now-t<86400 or not re.search(pattern,title,re.I):
            continue
        if now-t<1800 and re.search('faiz|rate decision|fomc|cpi|tüfe|nonfarm|earnings|bilanço|saldırı|attack',title,re.I):
            return None
        score=3*bool(re.search(r'\b(?:'+s+'|'+KEYS.get(s,s)+r')\b',title,re.I))
        score+=2*bool(re.search('faiz|enflasyon|bilanço|stok|earnings|fomc|cpi|istihdam|opec|yaptırım|tarife',title,re.I))
        score+=2*int(publisher(name).endswith(('.gov','.gov.tr','europa.eu')))
        score+=max(0,3-(now-t)/7200)
        if score<=best:continue
        best=score
        if re.search('faiz|interest rate|fomc|fed|ecb|tcmb',title,re.I):
            note='Faiz beklentisi değişirse tahvil getirileri ve döviz talebi etkilenebilir.'
        elif re.search('tüfe|enflasyon|cpi|nonfarm|istihdam',title,re.I):
            note='Beklenti üstü veri faiz indirimi beklentisini zayıflatabilir.'
        elif re.search('inventory|stocks of crude|stok|opec',title,re.I):
            note='Arz beklentilerindeki değişim fiyatı etkileyebilir.'
        elif re.search('earnings|bilanço|kâr',title,re.I):
            note='Şirket sonuçları fiyat boşluğu riskini artırabilir.'
        else:
            note='Haberin yön etkisi teyit edilmedi.'
        selected=f'{name} · {title[:145]}\n{note}\n{url if len(url)<=310 else "https://"+publisher(name)}'
    return selected or ''
