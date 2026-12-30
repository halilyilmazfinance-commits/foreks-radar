"""Private analytics. No network, publishing, model switching or new live vetoes."""
from collections import Counter, defaultdict
from statistics import mean
from html import escape
from datetime import datetime
from math import isfinite
from strategy import TR,day

def audit(r, history):
    d=r['sign']
    axes=[a for a in r.get('axes',{}).values() if a in (-1,1)]
    votes=sum(1 for a in axes if a==d)
    risk=abs(r['entry']-r['sl'])
    checks=r.get('comparison') or {}
    reasons=list(checks.get('blocked',[]))
    if len(axes)>=3 and votes*2<len(axes):reasons.append('Üst zaman uyumsuzluğu')
    if r.get('cost_r',0)>.12:reasons.append('Yüksek maliyet')
    if not r.get('room',True):reasons.append('Dar hedef alanı')
    if any(d*v<0 for v in r.get('drivers',{}).values() if isinstance(v,(float,int))):
        reasons.append('Ters makro etki')
    if r.get('flags',{}).get('sweep'):mode='Likidite dönüşü'
    elif r.get('body',0)>.9:mode='Momentum'
    elif abs(r['entry']-r.get('level',0))<=.2*r['atr']:mode='Geri test'
    else:mode=r.get('entry_mode','Belirsiz')
    if len(axes)<3:state='Eksik veri'
    elif max(votes,len(axes)-votes)>=.75*len(axes):
        state='Yükseliş' if sum(axes)>0 else 'Düşüş'
    else:state='Karışık eğilim'
    past=[x['net_r'] for x in history if x.get('symbol')==r['symbol'] and
          x.get('sign')==d and x.get('regime')==r.get('regime') and
          x.get('closed',float('inf'))<r['start'] and x.get('net_r') is not None
          and type(x.get('message')) is int]
    if len(past)>=30 and mean(past)<0:reasons.append('Zayıf geçmiş')
    return dict(mode=mode,market=state,risks=reasons,similar=len(past),
                prior=round(mean(past),4) if past else None,atr_r=round(r['atr']/risk,4))

def experiments(r):
    # Reuse minute bars already fetched by the original tracking loop.
    risk=abs(r['entry']-r['sl'])
    ratios={'0,75R':.75,'1,25R':1.25,'ATR':max(.5,min(2,1.5*r['atr']/risk)),
            'Başa baş':1,'İz süren':1.5,'Yarı kapama':1,'Yarı süre':1}
    for mode,rr in ratios.items():
        target=round(r['entry']+r['sign']*risk*rr,r['digits'])
        if target<=0 or target==r['entry']:continue
        x={k:r[k] for k in ('symbol','sign','start','end','entry','sl','digits','cost_r')}
        if mode=='Yarı süre':x['end']=(x['end']+x['start'])/2
        x.update(cursor=x['start'],version=6,tp=target,mode=mode,risk=risk,shadow=True)
        yield x

def advance(x,bars,now,outcome):
    if x.get('result'):return
    direction=x['sign']
    def gain(p):return direction*(p-x['entry'])/x['risk']
    for bar in bars:
        t,o,h,l,c,_=bar
        if t+60<=x['cursor']:continue
        if t+60>now:break
        result=outcome(x,[bar],min(now,t+60),60)
        if x['mode']=='Yarı kapama' and not x.get('half') and gain(h if direction==1 else l)>=.5:
            if t<x['start'] or t+60>x['end']:result='Belirsiz'
            elif result=='SL' and gain(o)>-1:result='Belirsiz'
            elif result=='TP':x['half']=True
        if result:break
        if t<x['start'] or t+60>x['end'] or x['cursor']!=t+60:continue
        best=gain(h if direction==1 else l)
        if best>=.5:
            if x['mode']=='Yarı kapama':x['half']=True
            if x['mode'] in ('Başa baş','İz süren'):
                lock=0 if x['mode']=='Başa baş' else best-.5
                if lock>gain(x['sl']):x['sl']=round(x['entry']+direction*lock*x['risk'],x['digits'])
    else:result=outcome(x,[],now,60)
    if not result:return
    x.update(result=result,closed=now)
    if result=='Belirsiz':return
    price={'TP':x['tp'],'SL':x.get('stop_exec',x['sl']),'Süre doldu':x.get('last_price')}[result]
    if price is None:x['result']='Belirsiz';return
    g=gain(price)
    if x.get('half'):g=.25+g*.5
    x['net_r']=round(g-x['cost_r'],5)

def track(db,history,now,outcome):
    for r in db['records']:
        for x in r.get('exits7',[]):
            if x.get('result'):continue
            rows=history.get(x['symbol'])
            if rows and all(a[0]<b[0] for a,b in zip(rows,rows[1:])):
                advance(x,rows,min(now,rows[-1][0]+60),outcome)
            if not x.get('result') and now>x['end']+86400:x.update(result='Belirsiz',closed=now)

def metrics(rows):
    done=[x for x in rows if x.get('result')]
    ok=[x for x in done if x.get('result') in ('TP','SL','Süre doldu') and
        x.get('net_r') is not None and isfinite(x['net_r']) and
        x.get('cost_r') is not None and isfinite(x['cost_r']) and x['cost_r']>=0]
    net=[x['net_r'] for x in ok]
    loss=-sum(n for n in net if n<0)
    return dict(n=len(ok),unknown=len(done)-len(ok),total=len(done),
        pf=round(sum(n for n in net if n>0)/loss,4) if loss else None,
        avg=round(mean(net),5) if net else None,
        stress=round(mean(x['net_r']-x['cost_r'] for x in ok),5) if ok else None)

def scan(db,now):
    h=db['health']
    s=h['selection']
    days=db.setdefault('coverage7',{})
    date=str(day(now))
    row=days.setdefault(date,dict(slots=[],sent=0,scans=0,stops={}))
    row['scans']+=1
    row['sent']+=s.get('sent',0)
    slot=int(now//900)
    if h['fresh'] and s['checked'] and h['news']>=2 and slot not in row['slots']:
        row['slots'].append(slot)
    reasons=h.get('rejections',{})
    reason=('Takvim' if reasons.get('takvim') else 'Fiyat yok' if not h['fresh'] else
            'Haber eksik' if h['news']<2 else 'Grafik yok' if not s['checked'] else
            'Seçim' if not s['eligible'] else 'Son kontrol')
    if not s.get('sent'):row['stops'][reason]=row['stops'].get(reason,0)+1
    for k in sorted(days)[:-365]:del days[k]
    h['release']=7
    h['reason7']='Yayımlandı' if s.get('sent') else reason

def review(db):
    stamp=db['heartbeat']
    dates={k for k,r in db.get('coverage7',{}).items() if k<=str(day(stamp)) and
           len(set(r['slots']))>=24 and max(r['slots'])-min(r['slots'])>=32}
    unique={}
    for x in db.get('shadow',[]):
        if (x.get('lab')=='Alternatif puan' and x.get('shadow') and x.get('validation')==1 and
            not x.get('paired') and x.get('result') and x['start']<=x.get('closed',0)<=stamp and
            str(day(x['start'])) in dates):
            unique.setdefault((x['symbol'],x['tf'],x['bar']),x)
    m=metrics(unique.values())
    year=db.get('year_review',{})
    checks=[len(dates)>=90,m['n']>=1000,(m['pf'] or 0)>=1.5,(m['stress'] or 0)>0,
            m['total']>0 and m['unknown']<.02*m['total'],year.get('end',0)-year.get('start',0)>=3*365*86400]
    for part in ('year','holdout'):
        z=year.get(part,{}).get('challenger',{})
        checks.append((z.get('profit_factor') or 0)>=1.5 and (z.get('mean_r') or 0)>0)
    return dict(m,days=len(dates),ready=all(checks))

def section(db):
    def fmt(x):return escape(str(x if x is not None else '—'))
    def table(title,heads,rows):
        return '<h2>'+title+'</h2><div><table><tr>'+''.join('<th>'+h+'</th>' for h in heads)+'</tr>'+''.join(
            '<tr>'+''.join('<td>'+fmt(v)+'</td>' for v in row)+'</tr>' for row in rows)+'</table></div>'
    rows=[x for x in db['records'] if type(x.get('message')) is int and x['message']>0]
    v=review(db)
    out='<h2>V7 · Bağımsız doğrulama</h2><p>'+('İncelemeye hazır' if v['ready'] else 'Ölçüm sürüyor')
    out+=f' · {v["days"]}/90 etkin gün · {v["n"]}/1000 sonuç · Kâr faktörü {fmt(v["pf"])} · Çift maliyet {fmt(v["stress"])} R. Otomatik geçiş kapalı.</p>'
    out+=table('Yayın takibi',['Gün','Tur','Etkin 15 dk','V7 yayını','Yayınsız turlar'],
        [(k,x['scans'],len(x['slots']),x['sent'],', '.join(f'{a} {b}' for a,b in x['stops'].items()))
        for k,x in sorted(db.get('coverage7',{}).items(),reverse=True)[:14]])
    out+=table('Son tarama · En yüksek 20 aday',['Ürün','Grafik','Yön','Puan','Giriş','TP','SL'],
        [(x.get('symbol'),x.get('tf'),{1:'AL',-1:'SAT'}.get(x.get('sign')),x.get('score'),x.get('entry'),x.get('tp'),x.get('sl'))
         for x in db.get('last_pool',{}).get('best',[])[:20]])
    out+=table('Karşıt görüş · Son 20 yayın',['Ürün','Eğilim','Giriş türü','Benzer kayıt','Ortalama R','Uyarı'],
        [(x['symbol'],a['market'],a['mode'],a['similar'],a['prior'],', '.join(a['risks']) or '—')
         for x in reversed(rows[-20:]) if (a:=x.get('audit7'))])
    groups=defaultdict(list)
    for r in rows:
        if 'score' in r:groups['Puan '+str(int(r['score']//10)*10)+'+ (10 puanlık dilim)'].append(r)
        if 'audit7' in r:
            groups['V7 • 1R'].append(r)
            for x in r.get('exits7',[]):groups['Deneme • '+x['mode']].append(x)
    out+=table('Çıkışlar ve puanlar',['Grup','Ölçülen','Eksik','Ortalama R','Çift maliyet R','Kâr faktörü'],
        [(k,m['n'],m['unknown'],m['avg'],m['stress'],m['pf']) for k,g in sorted(groups.items()) if (m:=metrics(g))])
    return out+'<p>Denemeler aynı girişleri kullanır. Eksik sonuçlar ortalamaya girmez. Hareketli stop izleyen dakikada geçerlidir. Puan kazanma olasılığı vermez.</p>'
