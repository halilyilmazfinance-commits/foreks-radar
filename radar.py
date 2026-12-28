import os,time,json,sys,socket
from pathlib import Path
from datetime import datetime,timezone
from strategy import SYMBOLS,TR,TERMS,allowed,priority,analyse,levels,resolve
from publish import telegram,mirror,caption,WARNING
from chart import draw
import news

def utc(t):
    return datetime.fromtimestamp(t,timezone.utc)

def profit(s,d,entry,p):
    return mt.order_calc_profit(mt.ORDER_TYPE_BUY if d==1 else mt.ORDER_TYPE_SELL,s,1.,entry,p)

def candidate(symbol,term,headline,now):
    name=aliases.get(symbol,symbol)
    if not mt.symbol_select(name,True):
        return
    info=mt.symbol_info(name)
    tick=mt.symbol_info_tick(name)
    if not info or getattr(info,'subscription_delay',False) or info.trade_mode!=getattr(mt,'SYMBOL_TRADE_MODE_FULL',4) or not tick or not (
        0<=now-tick.time<=45 and 0<tick.bid<=tick.ask and info.volume_min<=1<=info.volume_max):
        return
    tf,period,expiry,_=TERMS[term]
    raw=mt.copy_rates_from_pos(name,getattr(mt,'TIMEFRAME_'+tf),0,151)
    if raw is None or len(raw)<101 or not 0<=now-int(raw[-1]['time'])<period:
        return
    bars=[[float(b[k]) for k in ('time','open','high','low','close','tick_volume')] for b in raw[:-1]]
    if now-bars[-1][0]>2*period:
        return
    a=analyse(bars)
    if not a:
        return
    d=a['sign']
    entry=tick.ask if d==1 else tick.bid
    plan=levels(entry,tick.ask-tick.bid,a,info.trade_tick_size,info.digits,
                lambda p:profit(name,d,entry,p),info.trade_stops_level*info.point)
    if not plan:
        return
    ratio=abs(plan['tp']-entry)/a['atr']
    eta={'Kısa':('1–6 saat','6–12 saat'),'Orta':('1–3 gün','3–5 gün'),
         'Uzun':('1–2 hafta','2–4 hafta')}[term][ratio>2.5]
    return dict(**plan,**a,name=name,symbol=symbol,term=term,eta=eta,news=headline,
                start=now,end=now+expiry,cursor=int(now*1000)),bars

def save():
    tmp=state.with_suffix('.tmp')
    tmp.write_text(json.dumps(records,ensure_ascii=False),encoding='utf8')
    tmp.replace(state)

def send(r,text,image=None):
    field='reply' if image is None else 'message'
    r[field]='pending'
    save()
    if live:
        r[field]=telegram(text,image,r.get('message') if not image else None)
    else:
        print(text)
        if image:
            Path('preview.png').write_bytes(image)
        r[field]='demo'
    save()
    if live and os.getenv('RADAR_STAGE')=='2' and (image or r.get('x_message')):
        try:
            r['x_'+field]=mirror(text,image,r.get('x_message'))
            save()
        except Exception as exc:
            r['x_error']=field
            save()
            print('X aktarımı başarısız',type(exc).__name__)

def follow(r,now):
    if r.get('result') or r.get('message')=='pending':
        return
    until=min(now,r['end'])
    # UTC quote history in bounded chunks, including recovery after restarts.
    for _ in range(12):
        start=r['cursor']/1000
        if start>=until:
            break
        stop=min(start+900,until)
        rows=mt.copy_ticks_range(r['name'],utc(start),utc(stop),mt.COPY_TICKS_ALL)
        if rows is None:
            return
        hit=resolve(r,((int(t['time_msc']),float(t['bid']),float(t['ask'])) for t in rows
                       if t['time_msc']<=stop*1000))
        if stop-start>120 and (not len(rows) or int(rows[0]['time_msc'])>r['cursor']+120000):
            r['gap']=True
        if hit and r.get('gap'):
            r['result']='Belirsiz'
            send(r,r['symbol']+' · Veri boşluğu nedeniyle ilk temas doğrulanamadı.\n'+WARNING)
            return
        if hit:
            status,p,t=hit
            pnl=profit(r['name'],r['sign'],r['entry'],p)
            amount=f'{pnl:+.2f} USD' if pnl is not None else 'hesaplanamadı'
            r.update(result=status,exit=p,pnl=pnl,hit_ms=t)
            stamp=datetime.fromtimestamp(t/1000,TR).strftime('%d.%m %H:%M')
            send(r,f"{r['symbol']} · {status} seviyesine ulaştı · {stamp} TSİ\n"
                 f"İlk gözlenen fiyat {p:.{r['digits']}f} | 1 lot teorik brüt {amount}\n"
                 'Komisyon ve swap hariç. Gerçekleşmiş hesap sonucu değildir.\n'+WARNING)
            return
        r['cursor']=int(stop*1000)
        if stop>=r['end']:
            r['result']='Süre doldu'
            note='Veri boşluğu var. Sonuç kesinleştirilemedi.' if r.get('gap') else 'TP veya SL teması gözlenmedi.'
            send(r,f"{r['symbol']} · Süre doldu. {note}\n"+WARNING)
            return

def select(items,now):
    best=None
    for s in SYMBOLS:
        headline=news.context(s,items,now)
        if headline is None:
            continue
        for term in TERMS:
            if not allowed(records,s,term,now):
                continue
            try:
                pair=candidate(s,term,headline,now)
                if pair:
                    r,bars=pair
                    rank=r['score']+priority(s,records,now)+(3 if term=='Kısa' else 0)
                    if not best or rank>best[0]:
                        best=rank,r,bars
            except Exception as exc:
                print(s,type(exc).__name__)
    if best:
        _,r,bars=best
        pic=draw(r,bars)
        tick=mt.symbol_info_tick(r['name'])
        if not tick or time.time()-tick.time>45 or not 0<tick.bid<=tick.ask:
            return
        price=tick.ask if r['sign']==1 else tick.bid
        if abs(price-r['entry'])>.1*r['atr'] or tick.ask-tick.bid>.16*r['atr']:
            return
        r['start']=time.time()
        r['cursor']=int(r['start']*1000)
        r['server']=mt.account_info().server
        records.append(r)
        send(r,caption(r),pic)

def run():
    if not mt.initialize(**({'path':os.environ['RADAR_MT5']} if os.getenv('RADAR_MT5') else {})):
        raise SystemExit('MT5 terminalini açın.')
    feed_time=scan_time=0
    while True:
        account=mt.account_info()
        if not account or account.currency!='USD' or not mt.terminal_info().connected:
            print('Bağlı USD hesap bekleniyor.')
            time.sleep(15)
            continue
        if any(r.get('server')!=account.server for r in records):
            raise SystemExit('MT5 sunucusu değişti. Kayıtları kontrol edin.')
        now=time.time()
        for r in records:
            if 'pending' in (r.get('message'),r.get('reply')):
                print('Teslim belirsiz, kaydı kontrol edin:',r['symbol'])
                continue
            try:
                follow(r,now)
            except Exception as exc:
                print(r['symbol'],type(exc).__name__)
        if any(not r.get('result') for r in records):
            save()
        if now-feed_time>=600:
            items=news.scan()
            feed_time=now
            print('Güncel kaynaklar:', sorted({i[1] for i in items}))
        if now-scan_time>=180 and not any('pending' in (r.get('message'),r.get('reply')) for r in records):
            scan_time=now
            try:
                select(items,time.time())
            except Exception as exc:
                print('Tarama/teslim hatası',type(exc).__name__)
        time.sleep(15)

if __name__=='__main__':
    import MetaTrader5 as mt
    from dotenv import load_dotenv
    os.chdir(Path(__file__).resolve().parent)
    load_dotenv('radar.env')
    live='--live' in sys.argv
    if live and os.getenv('RADAR_STAGE')=='2' and not all(os.getenv(k) for k in
        ('RADAR_BUFFER_KEY','RADAR_BUFFER_ORG','RADAR_X_CHANNEL')):
        raise SystemExit('İkinci aşama için ayrı Buffer yapılandırması eksik.')
    if live and not all(os.getenv(k) for k in ['RADAR_CHAT','RADAR_TOKEN']):
        raise SystemExit('radar.env dosyasında Telegram ayarları eksik.')
    lock=socket.socket()
    lock.bind(('127.0.0.1',48671))
    aliases=json.loads(os.getenv('RADAR_SYMBOLS','{}'))
    state=Path('live.json' if live else 'demo.json')
    records=json.loads(state.read_text(encoding='utf8')) if state.exists() else []
    try:
        run()
    finally:
        mt.shutdown()
