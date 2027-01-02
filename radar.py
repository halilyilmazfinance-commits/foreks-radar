"""One independent scan per invocation, with encrypted persistent state."""
import os, time, json, hashlib, base64, sys, subprocess
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from cryptography.fernet import Fernet
from strategy import US, TR_STOCK, SYMBOLS, TERMS, allowed, priority, analyse, levels, deadline
from publish import telegram,mirror,caption,tp_message,WARNING
from telegram_panel import Panel
from chart import draw
import allocation,metalfeed,evaluation,oversight,factors as context
from collections import Counter,defaultdict
import v7,bist_feed,reconcile
import v6,macro6,context_v5,recovery,selection
import market, news, quality, events, sessions, v5, feeds_v5
from strategy import day,verify_plan
from math import isfinite

def storage():
    key=os.environ['RADAR_TOKEN'].encode()
    return Fernet(base64.urlsafe_b64encode(hashlib.sha256(b'foreks-radar-v2:'+key).digest()))

def save():
    if not live:return
    backup=db.pop('_daily_backup',False)
    tmp=state.with_suffix('.tmp')
    tmp.write_bytes(storage().encrypt(json.dumps(db).encode()))
    if storage().decrypt(tmp.read_bytes())!=json.dumps(db).encode():
        raise ValueError('Kayıt doğrulanamadı')
    tmp.replace(state)
    if os.getenv('GITHUB_ACTIONS')=='true':
        paths=['radar.enc']
        if backup:
            Path('radar-backup.enc').write_bytes(state.read_bytes())
            paths.append('radar-backup.enc')
        for args in (['add',*paths],['commit','-qm','Radar checkpoint'],['push','origin','HEAD:main']):
            subprocess.run(['git',*args],check=True,timeout=40)

def send(r,text,image=None):
    if r.get('shadow') or r.get('reply'):return
    if image is None:
        if r.get('result')!='TP' or type(r.get('message')) is not int or r['message']<=0:return
    elif r.get('message') or r.get('result'):return
    if not live:
        print('Önizleme',r['symbol'],r['term'])
        return
    field='message' if image else 'reply'
    panel=Panel(db,save)
    if panel.state:
        routes=panel.destinations()
        if not image:
            parents=r.get('message_groups') or {panel.state['primary']:r['message']}
            routes=[x for x in routes if type(parents.get(x)) is int and parents[x]>0]
        if not routes:return
        r[field]='pending'
        ledger=r.setdefault(field+'_groups',{})
        for target in routes:ledger[target]='pending'
        save()
        for target in routes:
            try:
                membership=panel.call('getChatMember',chat_id=target,user_id=int(os.environ['RADAR_TOKEN'].split(':')[0]))
                if membership.get('status')!='administrator' or membership.get('user',{}).get('is_bot') is not True or membership.get('can_post_messages') is False:raise ValueError('Yönetici değil')
                ledger[target]=telegram(text,image,None if image else parents[target],target=target)
            except Exception as exc:
                ledger[target]='uncertain'
                print('Grup teslimi doğrulanamadı',type(exc).__name__)
            save()
        delivered=[x for x in ledger.values() if type(x) is int]
        if delivered:r[field]=delivered[0]
        if image and delivered and r.get('delayed'):
            r['cursor']=r['start']=time.time()
            if not r.get('holding_days'):r['end']=deadline(r['term'],r['start'])
        if delivered and os.getenv('RADAR_STAGE')=='2' and (image or r.get('x_message')):
            try:r['x_'+field]=mirror(text,image,r.get('x_message'))
            except Exception:r['x_error']=field
        save()
        return
    r[field]='pending'
    save()
    try:
        r[field]=telegram(text,image,None if image else r['message'])
        if image and r.get('delayed'):
            r['cursor']=r['start']=time.time()
            if not r.get('holding_days'):r['end']=deadline(r['term'],r['start'])
    except Exception as exc:
        print('Teslim doğrulanamadı',type(exc).__name__)
        raise SystemExit(1)
    if os.getenv('RADAR_STAGE')=='2' and (image or r.get('x_message')):
        try:r['x_'+field]=mirror(text,image,r.get('x_message'))
        except Exception:r['x_error']=field
    save()

def candidate(s,term,headline,now,quotes,rates,reject=None,tf=None,pool=None):
    def skip(reason):
        if reject:reject(s,term,reason)

    tf=tf or market.frame(s,term)
    period=market.SECONDS[tf]
    asof=bist_feed.clock(quotes.get(s),now)
    bars=recovery.candles(s,tf,asof,quotes,db)
    if len(bars)<100:return skip('eksik_mum')
    if asof-bars[-1][0]>period*2.2:return skip('eski_mum')
    if any(x[0]>=y[0] for x,y in zip(bars,bars[1:])):return skip('mum_sırası')
    if pool is not None:
        preview=selection.preview(s,term,tf,bars,quotes[s],rates)
        if preview:pool[s,tf]=preview
    a=v5.features(bars)
    if not a:
        if bars[-1][2]==bars[-1][3]:return skip('hareketsiz_mum')
        if any(not all(map(isfinite,x)) or not 0<x[3]<=min(x[1],x[4])<=max(x[1],x[4])<=x[2] or x[5]<0 for x in bars):
            return skip('bozuk_mum')
        return skip('teknik_koşul')
    print('Teknik aday',s,term,tf,a['regime'])
    return build_plan(s,term,headline,now,quotes[s],rates,bars,tf,a,skip)

def build_plan(s,term,headline,now,quote,rates,bars,tf,a,skip):
    t,p,_=quote
    unit,digits,fx=market.contract(s,p,rates)
    p=round(p,digits)
    if s in TR_STOCK:
        if not 0<a['sign']*(p-a['level'])<1.2*a['atr']:return skip('hedef_stop')
        plan=bist_feed.size(s,p,a['sign'],a['atr'],fx)
        if plan:unit=plan.pop('unit')
    else:plan=levels(p,0,a,digits,unit,fx)
    if not plan:return skip('hedef_stop')
    cost=context.friction(db,s,quote,quality.friction(s,p))
    q=quality.setup(bars,a,plan,cost)
    # Only the cost ceiling is a hard filter. Experimental indicators are tracked separately.
    if cost>.18*abs(p-plan['sl']):return skip('maliyet')
    if abs(p-bars[-1][4])>.4*a['atr']:return skip('fiyat_uzak')
    a.update(cost_r=round(cost/abs(p-plan['sl']),5),strong=False,quality=0)
    if q:a.update(q)
    ratio=abs(plan['tp']-p)/a['atr']
    eta=term if term in ('3 ay','6 ay') else {
        'Kısa':('1–6 saat','6–12 saat'),'Orta':('1–3 gün','3–5 gün'),
        'Uzun':('1–2 hafta','2–4 hafta')}[term][ratio>2.5]
    ref='Gold API (örneklenmiş)' if s in market.SPOT else 'Yahoo Finance '+market.source(s)
    return dict(**plan,**a,symbol=s,term=term,eta=eta,news=headline,unit=unit,fx=fx,
                delayed=isinstance(quote,bist_feed.Delayed),ref=db["providers"].get(s,ref),tf=tf,quote=t,version=6,bar=bars[-1][0],start=now,end=deadline(term,now),cursor=now),bars

def refresh_entry(r,bars,q,rates,records,now,state=None):
    # Same closed setup only. Never move a target already crossed or reuse a stale quote.
    s=r['symbol']
    if not q:return 'son_fiyat_yok'
    if not bist_feed.ready(s,q,now):return 'son_seans_veya_fiyat_eski'
    if q[0]<r['quote']:return 'son_zaman_geriledi'
    if bool(r.get('delayed'))!=isinstance(q,bist_feed.Delayed):return 'veri_modu_değişti'
    if not bist_feed.current(r,now):return 'ilk_fiyat_eski'
    if r.get('version')!=6:return None if abs(q[1]-r['entry'])<=.1*r['atr'] else 'son_sapma'
    if not min(r['tp'],r['sl'])<q[1]<max(r['tp'],r['sl']):return 'seviye_geçildi'
    if bist_feed.clock(q,now)-r['bar']>=2*market.SECONDS[r['tf']]:return 'yeni_mum'
    if r.get('delayed') and q[1]==r['entry']:r['quote']=q[0]
    if s in (*metalfeed.METALS,'NASDAQ','DAX') and state is not None:
        cost=context.friction(state,s,q,quality.friction(s,q[1]))
        if cost>.18*abs(r['entry']-r['sl']):return 'son_maliyet'
        if abs(q[1]-r['entry'])<=.1*r['atr'] and cost/abs(r['entry']-r['sl'])<=r['cost_r']+.0001:return
    elif abs(q[1]-r['entry'])<=.1*r['atr']:return
    if q[0]<=r['quote']:return 'aynı_zamanda_farklı_fiyat'
    if abs(q[1]-r['entry'])>.4*r['atr']:return 'son_sapma'
    a=v5.features(bars)
    if not a or a['sign']!=r['sign']:return 'kırılım_değişti'
    reason=[]
    pair=build_plan(s,r['term'],r['news'],now,q,dict(rates,**{s:q[1]}),bars,r['tf'],a,reason.append)
    if not pair:return 'yeni_'+reason[0]
    new=pair[0]
    for key in ('axes','event','source_url','macro','official','lab'):
        if key in r:new[key]=r[key]
    new['entry_mode']=v6.align(new)
    n=v5.score(new,r['sign'] if r.get('event') else 0,r['drivers'],r['risk_penalty'],True)
    if 'comparison' in r:
        new['comparison']=evaluation.evaluate(new,bars,r['comparison']['ranges'],records)
        if new['comparison']['blocked']:return 'yeni_risk'
    if new['entry_mode']=='Geri çekilme bekle':return 'yeni_trend_ters'
    if n<allocation.score_floor(s,now,selection.FLOOR):return 'yeni_puan_düşük'
    if not selection.allowed_model(new):return 'yeni_teyit_yok'
    new['confidence']=v6.confidence(new,records)
    new['flags']={**r['flags'],**new['flags']}
    print('Giriş yeniden hesaplandı',s,n)
    r.update(new)
    return None

def outcome(r,rows,now,period=60):
    symbol=r['symbol']
    end=r['end']
    tolerance=0 if period else (60 if r.get("version")==6 else 2700)
    # When the horizon falls in a closure, inspect only the next opening print.
    reopen_at=None
    if now>=end and not r.get('holding_days') and not sessions.session(symbol,end):
        reopen_at=sessions.next_open(symbol,end)
    for t,o,h,l,c,v in rows:
        if t+period<=r['cursor']:continue
        if t+period>now:break
        if r.get('holding_days') and t>=end:break
        if t>end and not reopen_at:break
        if t>=946684800 and not sessions.session(symbol,t):continue
        if not all(isfinite(x) for x in (o,h,l,c)) or not 0<l<=min(o,c)<=max(o,c)<=h:
            return 'Belirsiz'
        if t-r['cursor']>tolerance:
            if not sessions.reopening(symbol,r['cursor'],t,period):
                r['gap']=True
                r['gap_at']=r['cursor']
                return 'Belirsiz'
        up=r['sign']==1
        if not r.get('gap') and t>=r['start']:
            if (o<=r['sl'] if up else o>=r['sl']):
                r['stop_time']=t
                r['stop_exec']=o
                return 'SL'
            if (o>=r['tp'] if up else o<=r['tp']):
                r.update(hit=t,opening_price=o)
                return 'TP'
        if t>=end:
            return 'Belirsiz' if r.get('gap') else 'Süre doldu'
        if t+period<=r['end']:
            r['last_price']=c
            r['last_time']=t+period
        stop=l<=r['sl'] if up else h>=r['sl']
        target=h>=r['tp'] if up else l<=r['tp']
        partial=t<r['start'] or t+period>r['end']
        if (stop or target) and (r.get('gap') or partial or (stop and target)):return 'Belirsiz'
        if stop:
            r['stop_time']=t
            r['stop_exec']=min(o,r['sl']) if up else max(o,r['sl'])
            return 'SL'
        if target and not partial:
            r['hit']=t
            return 'TP'
        r['cursor']=t+period if period else t+.001
    if now>=r['end']:
        if reopen_at and now<reopen_at+tolerance+period:return
        if r.get('gap') or end-r.get('last_time',0)>max(period,tolerance):return 'Belirsiz'
        return 'Süre doldu'

def follow(r,now,quotes,cache=None):
    if r.get('result'):return
    if r.get('message')=='pending':
        if now>=r['end']:r.update(result='Belirsiz',closed=now)
        return
    s=r['symbol']
    if s in market.SPOT and r.get('version')==6:
        if cache is None:cache={}
        if s not in cache:cache[s]=feeds_v5.attempt(lambda:v6.spot_history(s,r['cursor'],now))
        rows=cache[s] or []
        period=60
        if rows and rows[-1][0]+60<min(now,r['end']) and now<r['end']+86400:
            now=rows[-1][0]+60
        if not rows or rows[-1][0]+60<=r['cursor']:
            if now>r['end']+86400:r.update(result='Belirsiz',closed=now)
            return
    elif s in market.SPOT:
        rows=quotes[s][2] if s in quotes else []
        period=0
    else:
        if cache is None:cache={}
        if s not in cache:
            if r.get('delayed'):
                def closed_minutes():
                    t,_,m=market.yahoo(s,'M1')
                    return [x for x in m if x[0]+60<=min(t,now-900)]
                cache[s]=feeds_v5.attempt(closed_minutes)
            else:cache[s]=feeds_v5.attempt(lambda:v6.m1(s,r['cursor'],now))
        if cache[s] is None:raise OSError('M1')
        rows=cache[s]
        if r.get('delayed'):
            # Never use the unfinished tail of the 15-minute delayed feed.
            if now>r['end']+86400 and (not rows or rows[-1][0]+60<r['end']):
                r.update(result='Belirsiz',closed=now)
                return
            now=min(now-900,rows[-1][0]+60) if rows else now-900
            rows=[x for x in rows if x[0]+60<=now]
            if not rows and time.time()<r['end']+86400:return
            if not rows:
                r.update(result='Belirsiz',closed=time.time())
                return
        period=60
    if period and rows and any(x[0]>=y[0] for x,y in zip(rows,rows[1:])):
        status='Belirsiz'
    elif r.get('delayed'):
        status=bist_feed.activate(r,rows,now)
        if status=='waiting':return
        if not status:status=outcome(r,rows,now,period)
    else:status=outcome(r,rows,now,period)
    if not status:return
    settle(r,status,now)

def settle(r,status,now):
    r.update(result=status,closed=now)
    if status=='SL':
        r['review']=dict(stop_time=r.get('stop_time',now),entry_mode=r.get('entry_mode'),news=r.get('topic'),
                         stop_atr=round(abs(r['entry']-r['sl'])/r['atr'],2) if r.get('atr') else None,
                         gap_sl=r.get('stop_exec')!=r['sl'],later_tp=None)
    if status in ('TP','SL','Süre doldu') and 'entry' in r:
        price={'TP':r['tp'],'SL':r.get('stop_exec',r['sl']),'Süre doldu':r.get('last_price')}[status]
        if price is not None:
            risk=abs(r['entry']-r['sl'])
            r['net_r']=round(r['sign']*(price-r['entry'])/risk-r.get('cost_r',0),5)
    if r.get('shadow'):return
    if status=='TP':
        notify_tp(r)

def notify_tp(r):
    if r.get('reply') or r.get('shadow') or r.get('result')!='TP':return
    text=tp_message(r)
    if r.get('recovered_tp'):
        text=text.replace('✅ TP oldu','✅ TP oldu (geçmiş fiyatlarla teyit edildi)')
    send(r,text)

def recheck(now,history):
    for r,updated in reconcile.check(db,now,market,sessions,bist_feed,v6,history):
        r.clear()
        r.update(updated)
        status=r.get('result')
        if status=='TP':r['recovered_tp']=True
        if status in ('TP','SL','Süre doldu'):
            settle(r,status,r['closed'])
    # A group may have been paused when TP was confirmed. An uncertain
    # delivery is never retried blindly, and we only use original parents.
    for r in db['records']:
        if r.get('result')=='TP' and not r.get('reply') and not r.get('reply_groups') and type(r.get('message')) is int:
            notify_tp(r)

def fetch(s):
    try:
        if s in TR_STOCK:
            return bist_feed.observe(s,db)
        q=feeds_v5.quote(s,db)
        if q and s in ('NASDAQ','DAX'):
            db.setdefault('index_quotes',{}).pop(s,None)
            try:
                spread=context.index_cost(s,q)
                if spread:db['index_quotes'][s]=spread
            except Exception:pass
        if q and s in metalfeed.METALS:
            ticks=db.setdefault('metal_ticks',{})
            ticks.pop(s,None)
            try:
                tick=metalfeed.tick(s,q)
                ticks[s]=tick
                db['providers'][s]='Biquote + '+db['providers'][s]
                print('Spot kontrol',s,'spread',round(tick[2],5))
                return tick[0],tick[1],q[2]
            except (OSError,KeyError,TypeError,IndexError,ValueError) as exc:
                print('Spot ek kontrol',s,type(exc).__name__)
                if isinstance(exc,ValueError):return None
        return q
    except Exception as e:
        print(s,type(e).__name__)
        return None

def check_target():
    import urllib.request,urllib.parse
    token=os.environ['RADAR_TOKEN']
    chat=os.environ['RADAR_CHAT']
    try:
        payload=urllib.parse.urlencode({'chat_id':chat,'user_id':int(token.split(':')[0])}).encode()
        with urllib.request.urlopen('https://api.telegram.org/bot'+token+'/getChatMember',payload,timeout=15) as res:
            member=json.load(res)['result']
        if member['status']!='administrator' or not member['user']['is_bot']:
            raise ValueError()
    except Exception:
        raise SystemExit('Telegram yönetici yetkisi doğrulanamadı.') from None
    print('Telegram yönetici erişimi doğrulandı.')

def scan_order(core,cycle):
    # Interleave markets so the time budget cannot always favor the same list.
    from itertools import zip_longest
    shares=set(US+TR_STOCK+['NASDAQ','DAX'])
    other=list(dict.fromkeys(x for x in core+SYMBOLS[4+cycle%2::2] if x not in shares))
    def shift(seq):
        offset=cycle%len(seq)
        return seq[offset:]+seq[:offset]
    return ['NASDAQ','DAX']+[s for group in zip_longest(shift(other),shift(TR_STOCK),shift(US)) for s in group if s]

def scan_terms(cycle,core):
    # A rotating symbol is seen every second scan, so advance its horizon every pair.
    phase=cycle if core else cycle//2
    return ['Kısa',('Orta','Uzun','3 ay','6 ay')[phase%4]]

def run():
    if live and not Panel(db,save).state:
        for attempt in range(4):
            try:
                check_target()
                break
            except SystemExit:
                if attempt==3:raise
                time.sleep(2**attempt)
    records=db['records']
    market.charts.clear()
    started=time.time()
    db['scan_start']=started
    now=time.time()
    db['providers']={}
    db.setdefault('fallback_bars',{})
    db.setdefault('hourly',{})
    previous=db.get('heartbeat',now)
    lag=int(now-previous)
    if lag>1800:print('::warning::Tarama arası gecikme (sn)',lag)
    
    # Rotate markets and timeframes to keep provider traffic low.
    cycle=db.get('cycle',0)
    db['cycle']=cycle+1
    # Check all open FX pairs each round. Rotate the remaining open venues.
    core=list(market.SPOT)+['EURUSD','WTI','USDJPY','USDTRY','GBPUSD','USDCHF',
                           'USDCAD','AUDUSD','NZDUSD','EURJPY','GBPJPY','EURGBP','USDZAR']
    core=core+['NASDAQ','DAX']+US+TR_STOCK
    lists=allocation.refresh(db,now) if live else dict(BIST100=TR_STOCK,Nasdaq30=US,Crypto25=[])
    weekend=day(now).weekday()>=5
    wide=weekend or not live or cycle%2==0 or started-db.get('wide_scan',0)>=300
    # When the previous pool was thin, include the entire open universe again.
    if db.get('health',{}).get('selection',{}).get('shortage'):wide=True
    if wide:db['wide_scan']=started
    deep=set(allocation.rotate(core,lists,cycle//2,weekend=weekend))
    order=allocation.rotate(core,lists,cycle,wide)
    print('Tarama türü','Genel' if wide else 'Öncelikli')
    order=list(metalfeed.METALS)+[s for s in order if s not in metalfeed.METALS]
    group=list(dict.fromkeys([s for s in order if sessions.session(s,now)]
                             +[r['symbol'] for r in records+db.get('shadow',[]) if not r.get('result')]))
    # Refresh watched symbols without changing the publication rotation.
    watched={x['symbol'] for x in db.get('watch',[]) if now<=x['until']}
    requested=group+sorted(watched-set(group))
    print('Seans kapsamı',{'BIST':sum(s in group and bool(sessions.session(s,now)) for s in TR_STOCK),
          'Nasdaq hisseleri':sum(s in group and bool(sessions.session(s,now)) for s in US),
          'Endeksler':[s for s in ('NASDAQ','DAX') if s in group and sessions.session(s,now)]})
    # Neither external news nor derivative APIs touch the Telegram ledger.
    external=ThreadPoolExecutor(3)
    news_job=external.submit(news.scan,cycle)
    bist_symbols=[s for s in requested if s in TR_STOCK and sessions.session(s,now)]
    bist_report={}
    batch_job=external.submit(bist_feed.bulk,bist_symbols if live else [])
    deadline_at=time.monotonic()+65
    def bounded(s):
        if time.monotonic()>=deadline_at:return None
        token=market.budget.set(min(time.monotonic()+18,deadline_at))
        context_token=bist_feed.scan.set((batch_job,bist_report))
        try:return fetch(s)
        finally:
            bist_feed.scan.reset(context_token)
            market.budget.reset(token)
    with ThreadPoolExecutor(12) as pool:
        # Give skipped symbols a turn before the shared deadline on the next pass.
        deferred=set(db.get('quote_deferred',[]))
        ordered=sorted(requested,key=lambda s:(s not in deferred,s in TR_STOCK))
        tasks={s:pool.submit(bounded,s) for s in ordered}
        results={s:tasks[s].result() for s in requested}
    bist_health=bist_feed.summary(bist_symbols,bist_report)
    db['bist_observations']=bist_report
    if bist_symbols:
        print('BIST veri kontrolü',bist_health)
        if not any(bist_health['durum'].get(k) for k in ('güncel','gecikmeli_fiyat')):
            print('::warning::BIST için zaman damgası doğrulanmış veri yok.')
    now=time.time()
    quotes={s:q for s,q in results.items() if q and ((0<=now-q[0]<=300 and q[1]>0) or (isinstance(q,bist_feed.Delayed) and bist_feed.ready(s,q,now)))}
    market.archive(db['samples'],db.setdefault('hourly',{}))
    daily=market.reference()
    quotes={s:q for s,q in quotes.items() if market.sane(s,q[1],daily)}
    missing=[s for s in requested if s not in quotes and sessions.session(s,now)]
    db['quote_deferred']=missing
    if missing:print('Fiyat alınamayan açık ürünler',len(missing),missing)
    shadow=db.setdefault('shadow',[])
    if live:
        rotating=[s for s in quotes if s.endswith('-USD')]
        crypto_job=external.submit(context.crypto,db,rotating[:5]) if rotating else None
        metalfeed.refresh(db,quotes)
        if crypto_job:crypto_job.result()
    history={s:b for s in metalfeed.METALS if (b:=metalfeed.closed(db,s,'M1',time.time()))
             and not any(r['symbol']==s and not r.get('result') and r.get('cursor',0)<b[0][0] for r in records+shadow)}
    # Independent simulations must never consume one another's cooldown or quota.
    challenger=evaluation.challenger_rows(shadow)
    trends=[r for r in shadow if r.get('lab')=='EMA devam']
    lab=[r for r in shadow if not r.get('paired') and r.get('lab') not in ('ATR karşılaştırması','Alternatif puan','EMA devam')]
    for r in sorted(records+shadow,key=lambda r:r.get('cursor',0)):
        try:follow(r,now,quotes,history)
        except (KeyError,ValueError,OSError,IndexError,TypeError) as e:
            print('Takip',type(e).__name__)
            if now>r['end']+7*86400:r.update(result='Belirsiz',closed=now)
    if live:
        recheck(now,history)
        try:v7.track(db,history,now,outcome)
        except Exception as exc:print('::warning::V7 deneme ölçümü',type(exc).__name__)
    v6.audit(records,quotes,now,history)
    v6.monitor(db,now,quotes)
    quotes={s:q for s,q in quotes.items() if s in group}
    need_spot=any(s in quotes and (len(metalfeed.closed(db,s,'H1',time.time()))<100 or not metalfeed.closed(db,s,'M1',time.time())) for s in metalfeed.METALS)
    if live and need_spot:
        v6.backfill(db,now)
        feeds_v5.refresh_minutes(db,now)
    if need_spot or not live:feeds_v5.warm(db,now)
    if live and need_spot:recovery.spot_archive(db,time.time())
    print('Yerel saatlik örnek sayısı',{s:len(db['hourly'].get(s,[])) for s in market.SPOT})
    official=context_v5.refresh(db,time.time()) if live else {}
    macros=macro6.refresh(db,time.time()) if live else []
    calendar=events.refresh(db,time.time())
    items=news_job.result()
    external.shutdown()
    active=sorted(set(i[1] for i in items))
    # Keep headlines from rotating feeds until next fetch, never past the freshness window.
    cached=[tuple(i) for i in db.get('brief',[]) if 0<=time.time()-i[0]<5400]
    items=sorted({i[3]:i for i in cached+items}.values(),reverse=True)
    db['brief']=[i for i in items if 0<=time.time()-i[0]<5400][:500]

    now=time.time()
    seen=db.setdefault('quote_times',{})
    reasons={}
    by_group=defaultdict(Counter)
    def reject(symbol,term,reason):
        reasons[reason]=reasons.get(reason,0)+1
        by_group[allocation.category(symbol) or 'Genel'][reason]+=1
        print('Eleme',symbol,term,reason)
    valid={s:q for s,q in quotes.items() if bist_feed.ready(s,q,now)}
    quotes={s:q for s,q in valid.items() if q[0]>seen.get(s,0)}
    for s in group:
        if s not in quotes:
            reject(s,'-', 'seans_kapalı' if not sessions.session(s,now) else
                   'tekrar' if s in valid else (bist_report.get(s,{}).get('status','süre') if s in TR_STOCK else 'fiyat_yok') if not results[s] else 'fiyat_geçersiz')

    seen.update({s:q[0] for s,q in quotes.items()})
    print('Kaynaklar', {s:db['providers'].get(s) for s in quotes})
    print('Analize alınan fiyat sayısı',len(quotes),'Haber kaynakları',active,flush=True)
    ranked=[]
    plans={}
    continuation=[]
    examined=set()
    trial=None
    alternate=[]
    day_ranges={}
    factors={}
    axes={}
    opportunities=[]
    counts={}
    rates={s:q[1] for s,q in valid.items()}
    pool_quotes=valid
    gate=events.blocked(calendar,now)
    if gate:reject('*','-','takvim');print('Yeni sinyal bekliyor',gate)
    # Closed charts can be prefetched concurrently without sending anything.
    if live and not gate:
        def preload(s):
            token=market.budget.set(until)
            try:
                if time.monotonic()<until:market.chart_rows(s,'H1')
            except Exception:pass
            finally:market.budget.reset(token)
        until=time.monotonic()+9
        with ThreadPoolExecutor(8) as pool:list(pool.map(preload,[s for s in quotes if s in deep and s not in market.SPOT]))
    # Each cycle uses a fresh price snapshot and a fresh, deduplicated set of plans.
    # First pass includes every fresh symbol on its closed M15 series. Deep scans rotate.
    scanning=[] if gate else [(s,False) for s in quotes]+[(s,True) for s in quotes if s in deep]
    for s,detailed in scanning:
        if time.time()-started>(225 if wide else 125):reject(s,'-','süre');break
        if not bist_feed.ready(s,quotes[s],time.time()):reject(s,'-','gecikmiş_fiyat');continue
        if s in TR_STOCK and not sessions.ready('USDTRY',valid.get('USDTRY'),time.time()):
            reject(s,'-','eski_dönüşüm_kuru')
            continue
        available=allocation.available(records,s,now,lists)
        if not available and detailed:continue
        if not available:reject(s,'-','ürün_kotası')
        hold,macro=macro6.context(s,macros,now,quotes)
        if hold:reject(s,'-','makro');continue
        links,issuer_links=[],[]
        view,label,conflict=events.bias(s,items,now,links)
        extra,reason,blocked=events.issuer_bias(s,items,now,issuer_links)
        if blocked or (extra and view and extra!=view):reject(s,'-','şirket_haberi');continue
        if extra:view,label,links=extra,reason,issuer_links
        if conflict:reject(s,'-','çelişki');continue
        headline=news.context(s,items,now)
        if headline is None:reject(s,'-','haber_bekleme');continue
        if not detailed and s not in market.SPOT:
            chart=[b for b in quotes[s][2] if b[0]+900<=now][-150:]
            try:idea=evaluation.continuation(s,chart,quotes[s],rates,now)
            except (ArithmeticError,ValueError,TypeError,KeyError,IndexError):idea=None
            if idea and (not view or idea['sign']==view):continuation.append(idea)
        terms=scan_terms(cycle,s in core)
        if (s in metalfeed.METALS and terms[-1] in ('3 ay','6 ay')
            and len(market.calendar_bars(db['hourly'].get(s,[]),market.frame(s,terms[-1])))<101):
            terms[-1]='Orta' if terms[-1]=='3 ay' else 'Uzun'
        frames=selection.scans(s,terms)
        if detailed:frames=[x for x in frames if x[1]!='M15']
        else:frames=[x for x in frames if x[1]=='M15']
        for term,tf in frames:
            if s in metalfeed.METALS and tf in ('M5','M15','M30') and not metalfeed.closed(db,s,tf,now):continue
            if time.time()-started>(235 if wide else 132):break
            examined.add((s,tf))
            if not detailed and s not in market.SPOT and len(quotes[s][2])<100 and s not in deep and not s.endswith('-USD'):continue
            try:pair=candidate(s,term,headline,now,quotes,rates,reject,tf,plans)
            except Exception as e:
                reject(s,term,'veri_'+type(e).__name__)
                continue
            if not pair:continue
            r,bars=pair
            if view and view!=r['sign']:reject(s,term,'ters_haber');continue
            if view:r.update(event=label,source_url=links[0])
            def duplicate(rows):
                return any(x.get('bar')==r['bar'] and x['symbol']==s and x.get('tf')==r['tf'] for x in rows)
            if duplicate(records):reject(s,term,"aynı_mum");continue
            if r.get('version')==6:
                if s not in axes:
                    axes[s]=v6.trends(s,quotes,db,bist_feed.clock(quotes[s],now))
                r['axes']=axes[s]
                r['entry_mode']=v6.align(r)
                if macro:r['macro']={k:v for k,v in macro.items() if k!='prices'}
            signals=feeds_v5.drivers(s,quotes,factors,now)
            risk=v5.penalty(s,r['sign'],pool_quotes,records)
            n=v5.score(r,view,signals,risk,bist_feed.ready(s,quotes[s],time.time()))
            print('Puan',s,term,tf,n,r['grade'],'kırılım',r['baseline'])
            counts[r['grade']]=counts.get(r['grade'],0)+1
            selection.record(plans,r)
            if not available:continue
            if r.get('version')==6:
                if s not in day_ranges:
                    series=metalfeed.closed(db,s,'D1',now)
                    if not series and s not in market.SPOT and live:
                        series=feeds_v5.attempt(lambda:market.chart_rows(s,'D1')) or []
                    day_ranges[s]=evaluation.ranges(series,now)
                r['context']=context.context(s,items,valid,db,now)
                r['comparison']=evaluation.evaluate(r,bars,day_ranges[s],records)
                alt=r['comparison']
                caution=context.caution(r['context'])
                if caution:alt['blocked'].append(caution)
                if alt['blocked']:
                    for why in alt['blocked']:reject(s,term,why)
                    continue
                if alt['score']>=selection.FLOOR and selection.allowed_model(r) and not duplicate(challenger):
                    alternate.append((alt['score'],dict(r,flags=r['flags'].copy()),bars))
            floor=allocation.score_floor(s,now,selection.FLOOR)
            if n<floor:reject(s,term,f'puan_{floor}_altı');continue
            r['official']=context_v5.select(s,official)
            for name,value in r['official'].items():
                if value['delta']:r['flags'][name+' artış']=value['delta']>0
            for name,side in signals.items():
                r['flags']['Faktör '+name]=side==r['sign']
            if r.get('version')==6:
                r['confidence']=v6.confidence(r,records)
                opportunities.append(r)
            eligible=selection.allowed_model(r)
            if r.get('entry_mode')=='Geri çekilme bekle':reject(s,term,'ters_'+r.get('confirm_tf','trend'))
            elif not eligible:reject(s,term,'deneysel')
            elif not allowed(records,s,term,now):reject(s,term,'yayın_kotası')
            elif not quality.portfolio(records,s,r['sign'],now,valid):reject(s,term,'portföy')
            r['lab']='V6' if eligible else 'Deneysel'
            rank=selection.order(r,records,now)
            if n>=selection.FLOOR and eligible and allowed(records,s,term,now) and quality.portfolio(records,s,r['sign'],now,valid):
                ranked.append((rank,r,bars))
            if (not eligible and not duplicate(lab) and allowed(lab,s,term,now) and quality.portfolio(lab,s,r['sign'],now)
                    and (not trial or rank>trial[0])):trial=rank,dict(r,shadow=True)
    published=None
    comparison=dict(plans)
    for item in continuation:comparison[item['symbol'],'trend']=item
    real=evaluation.distinct({k:p for k,p in comparison.items()
        if bist_feed.ready(p['symbol'],valid.get(p['symbol']),time.time()) and
        bist_feed.clock(valid[p['symbol']],time.time())-p['bar']<2*market.SECONDS[p['tf']]})
    ranked=list(evaluation.finalists(ranked,lists))
    shortlist={'unique':len(real),'shortage':len(real)<20,'checked':len(examined),'plans':len(plans),'scored':sum(counts.values()),'eligible':len(ranked)}

    db['last_pool']={'time':now,'items':list(plans.values()),'best':real[:20]}
    shortlist['trend_candidates']=len(continuation)
    shortlist['compared']=min(20,len(real))
    if live:
        for item in sorted(continuation,key=lambda x:-x['score']):
            if item['score']<70:break
            if not bist_feed.ready(item['symbol'],valid[item['symbol']],time.time()):continue
            if not allowed(trends,item['symbol'],item['term'],now):continue
            if any(x.get('bar')==item['bar'] and x['symbol']==item['symbol'] for x in trends):continue
            shadow.append(item)
            break
    print('Seçim havuzu',shortlist,flush=True)
    # Pool depth controls scan breadth only. Keep individually fresh, scored candidates.
    scored_symbols={p['symbol'] for p in real}
    ranked=[item for item in ranked if item[1]['symbol'] in scored_symbols]
    for score,x,bars_for_trial in sorted(alternate,key=lambda t:-t[0]):
        if not live:break
        if not allowed(challenger,x['symbol'],x['term'],now) or not quality.portfolio(challenger,x['symbol'],x['sign'],now,valid):continue
        if not allocation.available(challenger,x['symbol'],now,lists):continue
        if not bist_feed.ready(x['symbol'],valid.get(x['symbol']),time.time()):continue
        fresh=fetch(x['symbol'])
        at=time.time()
        if not bist_feed.ready(x['symbol'],fresh,at) or fresh[0]<x['quote'] or abs(fresh[1]-x['entry'])>.1*x['atr']:continue
        if bist_feed.clock(fresh,at)-x['bar']>=market.SECONDS[x['tf']]*2 or events.blocked(calendar,at):continue
        if not market.sane(x['symbol'],fresh[1],daily) or not verify_plan(x):continue
        if not min(x['sl'],x['tp'])<fresh[1]<max(x['sl'],x['tp']):continue
        latest_cost=context.friction(db,x['symbol'],fresh,quality.friction(x['symbol'],fresh[1]))/abs(x['entry']-x['sl'])
        if not 0<=latest_cost<=.18:continue
        x['cost_r']=max(x['cost_r'],latest_cost)
        x['comparison']=evaluation.evaluate(x,bars_for_trial,x['comparison']['ranges'],records)
        score=x['comparison']['score']
        if score<selection.FLOOR or x['comparison']['blocked']:continue
        cur=market.conversion_symbol(x['symbol'])
        if cur and not bist_feed.ready(cur,valid.get(cur),at):continue
        shadow.append(dict(x,lab='Alternatif puan',validation=1,category=allocation.category(x['symbol']),shadow=True,score=score,grade=v5.grade(score),original_score=x['score'],
                           start=at,cursor=at,end=deadline(x['term'],at)))
        break
    print('Puan dağılımı',counts,'Takvim',len(macros))
    if trial and not events.blocked(calendar,time.time()):
        r=trial[1]
        fresh=fetch(r['symbol'])
        if bist_feed.ready(r['symbol'],fresh,time.time()) and market.sane(r['symbol'],fresh[1],daily) and fresh[0]>=r['quote'] and abs(fresh[1]-r['entry'])<=.1*r['atr']:
            r['start']=r['cursor']=time.time()
            r['end']=deadline(r['term'],r['start'])
            shadow.append(r)
            # Compare the same timestamp with an alternative ATR target in isolation.
            if r.get('version')==6:shadow.extend(v6.variants(r))
            else:
                twin=v5.variant(r)
                if twin:shadow.append(twin)
    checked=[]
    refreshed={}
    for _,r,bars in ranked:
        if time.time()-started>280:break
        if r['symbol'] not in refreshed:refreshed[r['symbol']]=fetch(r['symbol'])
        q=refreshed[r['symbol']]
        check=time.time()
        issue=refresh_entry(r,bars,q,rates,records,check,db)
        if issue:reject(r['symbol'],r['term'],issue);continue
        if not market.sane(r['symbol'],q[1],daily):reject(r['symbol'],r['term'],'son_kur');continue
        if r.get('version')==6:
            if not verify_plan(r):
                reject(r['symbol'],r['term'],'lot_tutarı')
                continue
            currency=market.conversion_symbol(r['symbol'])
            if currency and not bist_feed.ready(currency,valid.get(currency),check):
                reject(r['symbol'],r['term'],'eski_dönüşüm_kuru')
                continue
        checked.append((selection.order(r,records,check),r,bars,q))
    for _,r,bars,q in allocation.prioritize(sorted(checked,key=lambda x:x[0],reverse=True),lists):
        check=time.time()
        if not bist_feed.ready(r['symbol'],q,check) or not bist_feed.current(r,check):continue
        if not events.blocked(calendar,check):
            r['pool_size']=len(real)
            r['start']=r['cursor']=time.time()
            r['end']=deadline(r['term'],r['start'])
            r['ref']=db['providers'][r['symbol']]
            try:sessions.equity_plan(r)
            except (ValueError,KeyError,OverflowError):
                reject(r['symbol'],r['term'],'hisse_vadesi')
                continue
            pic=recovery.picture(draw,r,bars)
            if not pic:reject(r['symbol'],r['term'],'görsel');continue
            check=time.time()
            if (bist_feed.ready(r['symbol'],q,check) and not events.blocked(calendar,check)
                    and not macro6.context(r['symbol'],macros,check,{})[0]
                    and r['score']>=allocation.score_floor(r['symbol'],check,selection.FLOOR)
                    and allocation.available(records,r['symbol'],check,lists)
                    and allowed(records,r['symbol'],r['term'],check)):
                r['category']=allocation.category(r['symbol'])
                r['start']=r['cursor']=check
                if r.get('holding_days'):
                    r['end']=sessions.equity_end(r['equity_venue'],check,r['holding_days'])
                else:r['end']=deadline(r['term'],check)
                if r.get('version')==6:
                    if bist_feed.clock(q,check)-r['bar']>=2*market.SECONDS[r['tf']] or not bist_feed.current(r,check):
                        reject(r['symbol'],r['term'],'görsel_sonrası_süre')
                        continue
                    currency=market.conversion_symbol(r['symbol'])
                    if currency and not bist_feed.ready(currency,valid.get(currency),check):continue
                    if not verify_plan(r):continue
                    print('Pozisyon USD kontrolü',r['symbol'],r['gain'],r['loss'])
                if live:
                    try:
                        r['audit7']=v7.audit(r,records)
                        r['exits7']=[] if r.get('delayed') else list(v7.experiments(r))
                    except Exception as exc:print('::warning::V7 analiz',type(exc).__name__)
                if live and Panel(db,save).state and not Panel(db,save).destinations():
                    break
                records.append(r)
                send(r,caption(r),pic)
                if r.get('version')==6:
                    shadow.extend(v6.variants(r))
                    v6.watch(db,r,'Giriş karşılaştırması')
                else:
                    twin=v5.variant(r)
                    if twin:shadow.append(twin)
                published=r
                break
            else:reject(r['symbol'],r['term'],'görsel_sonrası_kontrol')
        else:reject(r['symbol'],r['term'],'son_takvim')
    for x in opportunities:
        if x is not published:v6.watch(db,x,'Filtre veya sıralama')
    shortlist['finalists']=len(checked)
    shortlist['sent']=int(published is not None)
    shortlist['daily']=sum(day(x['start'])==day(time.time()) and type(x.get('message')) is int for x in records)
    if published:
        published['compared']=shortlist.copy()
        print('Seçilen',published['symbol'],published['tf'],published['score'])
    used=allocation.counts(records,time.time())
    shortlist['quotas']={k:f'{used[k]}/{n}' for k,n in allocation.limits(time.time()).items()}
    print('Günlük dağılım',shortlist['quotas'])
    print('Günlük yayın',shortlist['daily'],'/',sum(allocation.limits(time.time()).values()),'Son kontrol',len(checked))
    print('Eleme özeti',reasons)
    # An extra observation during active tracking, without opening a second publisher.
    if live and os.getenv('GITHUB_ACTIONS')=='true':
        opened=[r for r in records+shadow if not r.get('result') and sessions.session(r['symbol'],time.time())]
        if opened and time.time()-started<65:
            time.sleep(65)
            more={s:fetch(s) for s in {x['symbol'] for x in opened if x['symbol'] in market.SPOT}}
            history={}
            for r in opened:
                try:follow(r,time.time(),{s:q for s,q in more.items() if q},history)
                except (OSError,KeyError,ValueError,TypeError,IndexError):print('::warning::Takip verisi eksik',r['symbol'])
    for name,rows in [('records',records),('shadow',shadow)]:
        db[name]=[r for r in rows if not r.get('result') or now-r.get('closed',r['start'])<365*86400]
        db.setdefault('stats',{})[name]=v5.report(db[name])
    db['heartbeat']=time.time()
    db['health']={'selection':shortlist,'rejections':reasons,'lag_seconds':lag,'fresh':len(quotes),'news':len(active),'grades':counts,
                  'pending':sum('pending' in (r.get('reply'),r.get('message')) for r in records)}
    db['health']['bist']=bist_health
    db['health']['watch']=len(db.get('watch',[]))
    db['health']['calendar_events']=len(macros)
    db['health']['source_coverage']={s:len(db['hourly'].get(s,[])) for s in ('XAUUSD','XAGUSD')}
    today=str(day(now))
    reports=db.setdefault('daily_reports',{})
    if today not in reports:db['_daily_backup']=True
    prev=reports.get(today,{})
    reports[today]=dict(db['health'],validation_scan=prev.get('validation_scan',False),scans=prev.get('scans',0)+1,
        total_plans=prev.get('total_plans',0)+len(real),
        total_eligible=prev.get('total_eligible',0)+shortlist['eligible'],
        full_pools=prev.get('full_pools',0)+int(selection.ready(real)),
        max_lag=max(lag,prev.get('max_lag',0)),delays=prev.get('delays',0)+int(lag>1800),
        strategies={k:quality.report([x for x in shadow if x.get('lab')==k and x.get('closed') and str(day(x['closed']))==today]) for k in {x.get('lab') for x in shadow if x.get('lab')}},
        no_news=prev.get('no_news',0)+int(not active),performance={name:quality.report([x for x in db[name] if str(day(x.get('closed',x['start'])))==today]) for name in ('records','shadow')})
    for key in sorted(reports)[:-90]:del reports[key]
    if not active or db['health']['pending'] or (not quotes and any(sessions.session(s,now) for s in group)):
        print('::warning::Akış veya teslim kontrolü gerekli')
    if live:
        if 'year_review' not in db and Path('annual.enc').is_file():
            try:db['year_review']=json.loads(storage().decrypt(Path('annual.enc').read_bytes()))
            except Exception:print('::warning::Geçmiş test raporu okunamadı')
        reports[today]['product_rejections']=prev.get('product_rejections',{})
        reports[today]['warnings']=prev.get('warnings',{})
        try:v7.scan(db,now)
        except Exception as exc:print('::warning::V7 raporu',type(exc).__name__)
        oversight.summarize(db,now,by_group)
        print('V7 tarama tamamlandı',db['health'].get('reason7','—'))
    if live and os.getenv('GITHUB_STEP_SUMMARY'):
        with open(os.environ['GITHUB_STEP_SUMMARY'],'a') as fh:
            print('### V7 •',today,'TSİ','\n\n',len(quotes),'analiz fiyatı •',len(active),'haber akışı •',lag,'sn tarama arası',file=fh)
            print('BIST veri kontrolü',bist_health,file=fh)
            print('Seçim',shortlist,file=fh)
            print('Puanlar',counts,'Eleme',reasons,file=fh)
            print('Günlük tarama',reports[today]['scans'],'· gecikme',reports[today]['delays'],
                  '· en uzun ara (sn)',reports[today]['max_lag'],file=fh)
    print('Süre (sn)',int(time.time()-started))
    print('Tarama bitti. Açık senaryo sayısı',sum(not r.get('result') for r in records))
    save()

def scan_due(state,now):
    return now-state.get('scan_start',state.get('heartbeat',0))>=(145 if 'scan_start' in state else 540)

if __name__=='__main__':
    from dotenv import load_dotenv
    load_dotenv('radar.env')
    live='--live' in sys.argv
    state=Path('radar.enc')
    if live and not all(os.getenv(k) for k in ('RADAR_TOKEN','RADAR_CHAT')):
        raise SystemExit('Telegram ayarları eksik.')
    if live and os.getenv('GITHUB_ACTIONS')=='true' and not state.exists():
        raise SystemExit('Şifreli kayıt yok. Otomatik sıfırlama yapılmadı.')
    db=json.loads(storage().decrypt(state.read_bytes())) if live and state.exists() else {'records':[],'samples':{}}
    if live and os.getenv('GITHUB_ACTIONS')=='true':
        backup=Path('radar-backup.enc')
        try:
            snapshot=json.loads(storage().decrypt(backup.read_bytes()))
            if not isinstance(snapshot['records'],list):raise ValueError()
            print('Şifreli kayıt ve yedek doğrulandı.')
        except Exception:
            print('::warning::Yedek doğrulanamadı')
    if live:
        try:Panel(db,save).poll()
        except Exception as exc:print('Panel denetimi',type(exc).__name__)
    if "--backup" in sys.argv and not scan_due(db,time.time()):
        print('Son tarama güncel, yedek tarama gerekmedi.')
        if '--loop' in sys.argv:
            seconds=db.get('scan_start',db.get('heartbeat',0))+150-time.time()
            Path('scan_wait').write_text(str(max(1,min(600,int(seconds)+1))))
    else:run()
