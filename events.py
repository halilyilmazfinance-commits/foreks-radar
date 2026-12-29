"""Scheduled releases and corroborated, explicit news events. Never infer missing data."""
from datetime import datetime
from zoneinfo import ZoneInfo
from urllib.request import Request,urlopen
from collections import defaultdict
import re
from news import publisher
from strategy import US

NY=ZoneInfo('America/New_York')
BLS='https://www.bls.gov/schedule/news_release/bls.ics'
FOMC='https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm'
IMPORTANT={'Consumer Price Index','Producer Price Index','Employment Situation',
           'Job Openings and Labor Turnover Survey','Employment Cost Index'}

def bls(text):
    for block in text.split('BEGIN:VEVENT')[1:]:
        info=dict(line.split(':',1) for line in block.splitlines() if ':' in line)
        title=info.get('SUMMARY','').strip()
        when=info.get('DTSTART;TZID=US-Eastern')
        if title in IMPORTANT and when and info.get('STATUS')!='CANCELLED':
            yield datetime.strptime(when,'%Y%m%dT%H%M%S').replace(tzinfo=NY).timestamp(),title

def fomc(text):
    pieces=re.split(r'(20\d\d) FOMC Meetings',text)
    for year,section in zip(pieces[1::2],pieces[2::2]):
        for month,days in re.findall(r'fomc-meeting__month[^>]*>\s*<strong>([^<]+)</strong>.*?fomc-meeting__date[^>]*>([0-9*\- ]+)',section,re.S):
            try:
                end=int(days.replace('*','').split('-')[-1])
                m=datetime.strptime(month.split('/')[-1].strip()[:3],'%b').month
                yield datetime(int(year),m,end,14,tzinfo=NY).timestamp(),'FOMC'
            except ValueError:continue

# Public release times from the official BLS iCalendar retrieved on 2026-12-28 UTC.
# This snapshot is a fallback. Rescheduled releases may differ.
BLS_FALLBACK = [[1799161200, "Job Openings and Labor Turnover Survey"],
    [1799415000, "Employment Situation"],
    [1799847000, "Consumer Price Index"],
    [1799933400, "Producer Price Index"],
    [1801229400, "Employment Cost Index"],
    [1801580400, "Job Openings and Labor Turnover Survey"],
    [1801834200, "Employment Situation"],
    [1802352600, "Consumer Price Index"],
    [1802439000, "Producer Price Index"],
    [1804253400, "Employment Situation"],
    [1804604400, "Job Openings and Labor Turnover Survey"],
    [1804685400, "Consumer Price Index"],
    [1804858200, "Producer Price Index"],
    [1806415200, "Job Openings and Labor Turnover Survey"],
    [1806669000, "Employment Situation"],
    [1807619400, "Consumer Price Index"],
    [1807705800, "Producer Price Index"],
    [1809088200, "Employment Cost Index"],
    [1809439200, "Job Openings and Labor Turnover Survey"],
    [1809693000, "Employment Situation"],
    [1810125000, "Consumer Price Index"],
    [1810211400, "Producer Price Index"],
    [1811944800, "Job Openings and Labor Turnover Survey"],
    [1812112200, "Employment Situation"],
    [1812630600, "Consumer Price Index"],
    [1812717000, "Producer Price Index"],
    [1814277600, "Job Openings and Labor Turnover Survey"],
    [1814531400, "Employment Situation"],
    [1815568200, "Consumer Price Index"],
    [1815654600, "Producer Price Index"],
    [1816950600, "Employment Cost Index"],
    [1817301600, "Job Openings and Labor Turnover Survey"],
    [1817555400, "Employment Situation"],
    [1817901000, "Producer Price Index"],
    [1817987400, "Consumer Price Index"],
    [1819720800, "Job Openings and Labor Turnover Survey"],
    [1819974600, "Employment Situation"],
    [1820579400, "Producer Price Index"],
    [1820925000, "Consumer Price Index"],
    [1822744800, "Job Openings and Labor Turnover Survey"],
    [1822998600, "Employment Situation"],
    [1823517000, "Consumer Price Index"],
    [1823603400, "Producer Price Index"],
    [1824813000, "Employment Cost Index"],
    [1825164000, "Job Openings and Labor Turnover Survey"],
    [1825417800, "Employment Situation"],
    [1825853400, "Consumer Price Index"],
    [1826026200, "Producer Price Index"],
    [1827673200, "Job Openings and Labor Turnover Survey"],
    [1827840600, "Employment Situation"],
    [1828445400, "Consumer Price Index"],
    [1828877400, "Producer Price Index"]]

def fallback(calendar,now):
    current=calendar.get('BLS',{})
    if now-current.get('time',0)<=172800 and current.get('rows'):return
    remaining=[row for row in BLS_FALLBACK if row[0]>=now-3600]
    if remaining:
        calendar['BLS']={'rows':remaining,'time':0,'snapshot':'2026-12-28'}
        print('BLS yedek takvimi 2026-12-28',len(remaining))
    else:
        calendar.pop('BLS',None)

def refresh(db,now):
    calendar=db.setdefault('events',{})
    for name,url,parse in [('BLS',BLS,bls),('Fed',FOMC,fomc)]:
        last=calendar.get(name,{})
        if now-last.get('time',0)<21600:continue
        try:
            with urlopen(Request(url,headers={'User-Agent':'ForeksRadar/1.0'}),timeout=8) as res:
                rows=sorted((t,k) for t,k in parse(res.read(3000000).decode()) if t>now-86400)
            if not rows:raise ValueError('empty')
            calendar[name]={'time':now,'rows':rows}
        except (OSError,ValueError) as exc:
            print('Takvim erişimi',name,type(exc).__name__)
    fallback(calendar,now)
    print('Takvim', {k:len(v['rows']) for k,v in calendar.items() if now-v['time']<172800 or v.get('snapshot')})
    return calendar

def blocked(calendar,now):
    for name in ('Fed','BLS'):
        data=calendar.get(name,{})
        if data.get('snapshot'):
            for t,title in data['rows']:
                if -1800<=now-t<=1800:return title
        if now-data.get('time',0)>172800 or not data.get('rows'):
            # Backup blackout during usual release hours if the official source is unavailable.
            dt=datetime.fromtimestamp(now,NY)
            hour=dt.hour+dt.minute/60
            if dt.weekday()<5 and ((name=='BLS' and 8<=hour<=10.5) or
                                    (name=='Fed' and dt.weekday()==2 and 13<=hour<=15.5)):
                return 'Takvim eksik'
            continue
        for t,title in data['rows']:
            if (-3600<=now-t<=5400 if title=='FOMC' else -1800<=now-t<=1800):return title

# Each case requires a completed event and explicit direction, not just a topic match.
RULES=[
 ('Fed faiz artırımı',r'\bfed\b.{0,35}(?:faiz\w* artırdı|raises rates|hikes rates)',1,'USD'),
 ('Fed faiz indirimi',r'\bfed\b.{0,35}(?:faiz\w* indirdi|cuts rates|lowers rates)',-1,'USD'),
 ('ABD enflasyonu yüksek',r'(?:abd|u\.?s\.? ).{0,22}(?:tüfe|enflasyon|cpi).{0,35}(?:beklentileri aştı|beklentinin üzerinde geldi|hotter than expected|above forecast)',1,'USD'),
 ('ABD enflasyonu düşük',r'(?:abd|u\.?s\.? ).{0,22}(?:tüfe|enflasyon|cpi).{0,35}(?:beklentinin altında kaldı|cooler than expected|below forecast)',-1,'USD'),
 ('ECB faiz artışı',r'\b(?:ecb|amb)\b.{0,30}(?:faiz\w* artırdı|raises rates)',1,'EUR'),
 ('ECB faiz indirimi',r'\b(?:ecb|amb)\b.{0,30}(?:faiz\w* indirdi|cuts rates)',-1,'EUR'),
 ('OPEC üretim kesintisi',r'opec.{0,44}(?:üretimi kıstı|üretimi azalttı|cuts output|agrees to cut production)',1,'oil'),
 ('OPEC üretim artışı',r'opec.{0,44}(?:üretimi artırdı|raises output|increases production)',-1,'oil'),
 ('ABD ham petrol stokları',r'(?:eia|abd|us ).{0,35}(?:ham petrol stok|crude (?:stocks|inventories)).{0,35}(?:beklenenden fazla azaldı|fell more than expected)',1,'oil'),
 ('ABD ham petrol stokları',r'(?:eia|abd|us ).{0,35}(?:ham petrol stok|crude (?:stocks|inventories)).{0,35}(?:beklenenden fazla arttı|rose more than expected)',-1,'oil')]
def bias(s,items,now,sources=None):
    views=defaultdict(list)
    for t,name,title,url in items:
        if not 0<=now-t<=10800 or re.search(r'\?|yapabilir|bekleniyor|tahmin ediliyor|may |might |could |expected to |rumou?r|iddia|yalanladı|last year',title,re.I):continue
        for key,pattern,d,asset in RULES:
            if asset=='oil':side=int(s in ('WTI','BRENT'))
            elif asset=='USD' and s in ('XAUUSD','XAGUSD','NASDAQ','SP500'):side=-1
            else:side=int(s.startswith(asset))-int(s.endswith(asset))
            if side and re.search(pattern,title,re.I):
                views[(key,d*side)].append((t,publisher(name),title.lower(),url))
    if len({d for _,d in views})>1:return 0,'Çelişkili haber',True
    for (label,d),reports in views.items():
        if corroborated(reports,sources):return d,label,False
    return 0,'',False

# Company-specific reports require an explicit issuer and two publishers.
def issuer_bias(s,items,now,sources=None):
    from strategy import TR_STOCK,US
    from news import KEYS
    if s not in TR_STOCK+US+['XAGUSD','WTI']:return 0,'',False
    if s=='XAGUSD':
        rules=[('Sanayi talebi',r'(?:silver|gümüş).{0,40}(?:industrial demand rose|sanayi talebi arttı)',1),
               ('Sanayi talebi',r'(?:silver|gümüş).{0,40}(?:industrial demand fell|sanayi talebi azaldı)',-1)]
    elif s=='WTI':
        rules=[('Arz kesintisi',r'(?:oil|petrol|hormuz|hürmüz).{0,40}(?:supply disrupted|sevkiyatı durdu|exports halted)',1)]
    else:
        issuer=r'\b(?:'+s+'|'+KEYS[s]+r')\b.{0,55}'
        rules=[('Bilanço',issuer+r'(?:beats (?:earnings|estimates)|kârı beklentileri aştı)',1),
               ('Bilanço',issuer+r'(?:misses (?:earnings|estimates)|kârı beklentinin altında)',-1)]
        if s in TR_STOCK:
            rules.extend([('TCMB',r'tcmb.{0,24}faiz\w* indirdi',1),('TCMB',r'tcmb.{0,24}faiz\w* artırdı',-1)])
    found=defaultdict(list)
    for t,name,title,url in items:
        if not 0<=now-t<=10800 or re.search(r'\?|bekleniyor|could|may |might|iddia|rumor|forecast',title,re.I):continue
        for label,pattern,d in rules:
            if re.search(pattern,title,re.I):found[label,d].append((t,publisher(name),title.casefold(),url))
    if len({d for label,d in found})>1:return 0,'Çelişkili haber',True
    for (label,d),rows in found.items():
        if corroborated(rows,sources):return d,label,False
    return 0,'',False

def corroborated(rows,sources):
    from urllib.parse import urlsplit
    for t,a,c,u in rows:
        for z,b,e,v in rows:
            if abs(t-z)>3600 or a==b or c==e or u==v:continue
            if sources is not None:
                for link in sorted((u,v),key=len):
                    try:parsed=urlsplit(link)
                    except ValueError:continue
                    if (parsed.scheme=='https' and parsed.hostname and not parsed.username
                        and len(link.encode('utf-16-le'))<=1100 and not any(x.isspace() for x in link)):
                        sources.append(link)
                if not sources:continue
            return True
    return False
