"""Dated research observations. Never used to change a live grade."""
import re
import urllib.request
from datetime import datetime,timezone
from concurrent.futures import ThreadPoolExecutor
from math import isfinite
from xml.etree import ElementTree
from strategy import US

def read(url):
    with urllib.request.urlopen(url,timeout=6) as response:
        body=response.read(1500001)
    if len(body)>1500000:raise ValueError('oversized')
    return body

def treasury(today,real):
    series='daily_treasury_'+('real_' if real else '')+'yield_curve'
    field='tdr'
    url=('https://home.treasury.gov/resource-center/data-chart-center/interest-rates/pages/xml'
         f'?data={series}&field_{field}_date_value={today.year}')
    names={'TC_10YEAR':'Reel 10Y'} if real else {'BC_2YEAR':'ABD 2Y','BC_10YEAR':'ABD 10Y günlük'}
    rows={}
    for item in ElementTree.fromstring(read(url)).findall('.//{*}properties'):
        data={x.tag.split('}')[-1]:x.text for x in item}
        day=datetime.fromisoformat(data['NEW_DATE']).date()
        if 0<=(today-day).days<=9:rows[day]=data
    dates=sorted(rows)
    if len(dates)<2 or (today-dates[-1]).days>5:return {}
    out={}
    for key,name in names.items():
        if not all(rows[d].get(key) for d in dates[-2:]):continue
        a,b=[float(rows[d][key]) for d in dates[-2:]]
        if all(isfinite(x) and abs(x)<50 for x in (a,b)):
            out[name]=dict(date=str(dates[-1]),delta=round((b-a)*100,3),unit='bp')
    return out

def oil(today,key,name):
    url='https://www.eia.gov/dnav/pet/hist/LeafHandler.ashx?n=PET&s='+key+'&f=W'
    body=read(url).decode('latin1')
    if key.lower()+'w.xls' not in body.lower():return {}
    release=re.search(r'>Release Date: (\d+/\d+/\d+)',body)
    if not release:return {}
    date=datetime.strptime(release[1],'%m/%d/%Y').date()
    if not 0<=(today-date).days<=8:return {}
    rows={}
    for row in body.split('</tr>')[-35:]:
        year=re.search(r"(\d{4})-[A-Za-z]{3}</td>",row)
        if not year:continue
        for md,value in re.findall(r"([0-9]{2}/[0-9]{2})&nbsp;</td>\s*<td class='B3'>([\d,.]+)&",row):
            day=datetime.strptime(year[1]+'/'+md,'%Y/%m/%d').date()
            if 0<=(date-day).days<=16:rows[day]=float(value.replace(',',''))
    dates=sorted(rows)
    if len(dates)<2 or (dates[-1]-dates[-2]).days!=7 or (date-dates[-1]).days>8:return {}
    return {name:dict(date=str(date),week=str(dates[-1]),delta=round(rows[dates[-1]]-rows[dates[-2]],3),
                      unit={'WCESTUS1':'bin varil','WCRFPUS2':'bin varil/gün','WPULEUS3':'yüzde puan'}[key])}

def refresh(db,now):
    today=datetime.fromtimestamp(now,timezone.utc).date()
    cache=db.get('official_series',{})
    if 0<=now-cache.get('at',-86400)<3600:return cache['data']
    jobs=[(treasury,True),(treasury,False),(oil,'WCESTUS1','EIA stok'),
          (oil,'WCRFPUS2','EIA üretim'),(oil,'WPULEUS3','EIA kapasite')]
    def load(job):
        try:return job[0](today,*job[1:])
        except Exception:return {}
    data={}
    with ThreadPoolExecutor(5) as pool:
        for result in pool.map(load,jobs):data.update(result)
    db['official_series']=dict(at=now,data=data)
    print('Resmî seri sayısı',len(data))
    return data

def select(s,data):
    if s=='WTI':return {k:v for k,v in data.items() if k.startswith('EIA')}
    if s in US+['NASDAQ','EURUSD','XAUUSD','XAGUSD']:
        return {k:v for k,v in data.items() if not k.startswith('EIA')}
    return {}
