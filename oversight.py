"""Private operational reports, stored only inside the existing encrypted snapshot."""
from collections import Counter
from datetime import datetime
import html, json, os, threading
from http.server import BaseHTTPRequestHandler,HTTPServer
from pathlib import Path
from strategy import TR,day
import evaluation,allocation

def summarize(db,now,by_group):
    today=str(day(now))
    reports=db['daily_reports']
    target=reports[today]
    rows=[r for r in db['records'] if type(r.get('message')) is int and r['message']>0]
    sent=[r for r in rows if day(r['start'])==day(now)]
    done=[r for r in rows if r.get('closed') and day(r['closed'])==day(now)]
    stat=evaluation.metrics(done)
    if stat['net_usd'] is not None:stat['gross_usd']=round(stat['net_usd']+stat['cost_usd'],2)
    target.update(manager=stat,published=len(sent),open_total=sum(not x.get('result') for x in rows))
    def best(key):
        groups={x.get(key) for x in done if x.get('net_r') is not None and x.get(key)}
        if not groups:return '—'
        return max(sorted(groups),key=lambda k:sum(x['net_r'] for x in done if x.get(key)==k and x.get('net_r') is not None))
    target.update(best_product=best('symbol'),best_frame=best('tf'))
    agg=target.setdefault('product_rejections',{})
    for k,counts in by_group.items():agg[k]=dict(Counter(agg.get(k,{}))+counts)
    health=db['health']
    warnings=[]
    if health['lag_seconds']>600:warnings.append('Tarama gecikti')
    if health['pending']:warnings.append('Telegram teslimi belirsiz')
    if health['news']<2:warnings.append('Haber teyidi yetersiz')
    if not health['fresh']:warnings.append('Güncel fiyat yok')
    if health.get('selection',{}).get('shortage'):warnings.append('20 bağımsız aday bulunamadı')
    last=max((x['start'] for x in rows),default=db.setdefault('observed_since',now))
    if now-last>=10800 and health['fresh'] and len(sent)<20:warnings.append('Üç saattir sinyal yok')
    if any('pending'==x.get('reply') for x in db['records']):warnings.append('TP teslimi belirsiz')
    health['warnings']=warnings
    for w in warnings:
        if w!='20 bağımsız aday bulunamadı':print('::warning::'+w)
    target['warnings']=dict(Counter(target.get('warnings',{}))+Counter(warnings))
    trials=[x for x in db.get('shadow',[]) if x.get('lab')=='Alternatif puan' and x.get('closed')]
    target['alternative']=evaluation.metrics(trials)
    target['live_days']=sum(bool(x.get('manager')) for x in reports.values())
    target['live_totals']=evaluation.metrics(rows)
    return target

def section(db):
    days=db.get('daily_reports',{})
    if not days:return ''
    out=['<h2>Özel günlük değerlendirme</h2>']
    year=db.get('year_review')
    if year:
        out.append('<p>29 Aralık 2025 – 28 Aralık 2026 UTC · Saatlik teknik karşılaştırma · 62 ürün. Güncel haberler, hesap koşulları, tüm zaman dilimleri ve günlük kotalar yeniden oluşturulmadı. Belirsiz kayıtlar getiri hesabı dışında.</p>')
        for period,label in [('year','12 ay'),('holdout','Son %40')]:
            for key,title in [('legacy','Mevcut puan'),('challenger','Alternatif puan')]:
                sample=year[period][key]
                out.append(f'<p>{label} · {title} · {sample["priced"]} fiyatlanmış · {sample["n"]-sample["priced"]} belirsiz · Kâr faktörü {sample["profit_factor"]} · Ortalama R {sample["mean_r"]}</p>')
        out.append('<p>Yeni model otomatik olarak yayına geçmez. Kabul için en az 500 fiyatlanmış sanal sonuç, 30 canlı izleme günü, maliyet sonrası pozitif ortalama ve en az 1,30 kâr faktörü aranır.</p>')
    for date in sorted(days,reverse=True)[:30]:
        t=days[date]
        if 'manager' not in t:continue
        m=t['manager']
        out.append('<details'+(' open' if date==max(days) else '')+'><summary>'+html.escape(date)+' · '+str(t['published'])+' yayın · '+str(t['open_total'])+' açık</summary>')
        def fmt(x):return '—' if x is None else html.escape(str(x))
        n=m['counts']
        out.append('<p>Gün içinde kapananlar · '+' · '.join(fmt(k)+' '+fmt(v) for k,v in n.items())+'</p>')
        out.append('<p>'+' · '.join(k+' '+fmt(m.get(v)) for k,v in [('Brüt USD','gross_usd'),('Tahmini maliyet USD','cost_usd'),('Net USD','net_usd'),('Kâr faktörü','profit_factor'),('En uzun zarar serisi','loss_run'),('Azami düşüş R','max_dd_r')])+'</p>')
        out.append('<p>Net R toplamı en yüksek ürün ve grafik · '+fmt(t['best_product'])+' / '+fmt(t['best_frame'])+'</p>')
        for k,limit in allocation.LIMITS.items():
            why=Counter(t.get('product_rejections',{}).get(k,{})).most_common(3)
            out.append('<p>'+fmt(k)+' · '+fmt(t.get('selection',{}).get('quotas',{}).get(k,'—'))+' · '+', '.join(fmt(a)+' '+str(v) for a,v in why)+'</p>')
        out.append('<p>Uyarılar · '+fmt(t.get('warnings',{}))+'</p>')
        alt=t['alternative']
        out.append('<p>Alternatif puan · '+fmt(alt['priced'])+' sonuç · ortalama R '+fmt(alt['mean_r'])+' · kâr faktörü '+fmt(alt['profit_factor'])+'</p>')
        out.append('<p>İzlenen gün '+fmt(t['live_days'])+' / 30 · canlı toplamda fiyatlanmış sonuç '+fmt(t['live_totals']['priced'])+'</p></details>')
    return ''.join(out)

def serve():
    # Decrypt in memory on demand. No unencrypted HTML saved to disk.
    from dotenv import load_dotenv
    import panel6,radar,secrets
    load_dotenv('radar.env')
    key=radar.storage()
    route='/'+secrets.token_urlsafe(24)
    class View(BaseHTTPRequestHandler):
        def log_message(self,*args):pass
        def do_GET(self):
            if self.path!=route or self.headers.get('Host')!='127.0.0.1:'+str(self.server.server_port):
                self.send_error(404)
                return
            data=json.loads(key.decrypt(Path('radar.enc').read_bytes()))
            body=panel6.report(data).encode()
            self.send_response(200)
            self.send_header('Content-Type','text/html; charset=utf-8')
            self.send_header('Cache-Control','private, no-store')
            self.send_header('Referrer-Policy','no-referrer')
            self.send_header('Content-Security-Policy',"default-src 'none'; style-src 'unsafe-inline'; frame-ancestors 'none'")
            self.end_headers()
            self.wfile.write(body)
    with HTTPServer(('127.0.0.1',0),View) as server:
        print('http://127.0.0.1:'+str(server.server_port)+route,flush=True)
        server.serve_forever()
if __name__=='__main__':serve()
