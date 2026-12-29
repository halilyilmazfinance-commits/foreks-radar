"""Private offline report from the encrypted database. Do not commit output."""
from datetime import datetime,timedelta
from statistics import mean
from html import escape
from pathlib import Path
import json,os,quality
from strategy import TR,day

def report(db):
    stamp=db['heartbeat']
    now=datetime.fromtimestamp(stamp,TR)
    rows=db['records']
    lab=db.get('shadow',[])
    health=db['health']
    def num(x):return '—' if x is None else f'{x:.2f}'.replace('.',',')
    def table(title,sets):
        body=''
        for label,group in sets:
            m=quality.report(group)
            c=m['counts']
            times=[(x['hit']-x['start'])/60 for x in group if x.get('result')=='TP' and 'hit' in x]
            usd=[x['net_r']*abs(x['loss']) for x in group if x.get('net_r') is not None and x.get('loss') is not None]
            values=[escape(str(label)),m['n'],c.get('TP',0),c.get('SL',0),c.get('Belirsiz',0),num(m['sum_r'] if m['priced'] else None),num(m['mean_r']),num(m['max_dd_r'] if m['priced'] else None),num(sum(usd) if usd else None),num(mean(times) if times else None)]
            body+='<tr>'+''.join(f'<td>{v}</td>' for v in values)+'</tr>'
        if not body:body='<tr><td colspan="10">Henüz kayıt yok</td></tr>'
        return '<h2>'+title+'</h2><div><table><thead><tr>'+''.join('<th>'+v+'</th>' for v in ['Grup','Kapanan','TP','SL','Belirsiz','Net R','Ortalama R','Düşüş R','Model USD','TP dk'])+'</tr></thead><tbody>'+body+'</tbody></table></div>'
    def groups(data,key):
        out={}
        for row in data:out.setdefault(row.get(key,'Diğer'),[]).append(row)
        return sorted(out.items(),key=lambda pair:quality.report(pair[1])['sum_r'],reverse=True)
    output="""<!doctype html><html lang="tr"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>V6 • İşlem radarı</title><style>
body{background:#091522;color:#eff5fa;font:15px system-ui;margin: auto;max-width:1100px;padding:28px 16px}
b,th{color:#f6c875}h1{font-size:clamp(26px,5vw,44px);margin:8px 0}h2{margin:28px 0 10px;font-size:20px}p{color:#b4c6d4;line-height:1.6}
section{display:grid;grid-template-columns:repeat(auto-fit,minmax(125px,1fr));gap:10px}
article,div{background:#122437;border:1px solid #243b51;border-radius:14px;overflow:auto}
article{padding:18px;color:#b4c6d4}strong{display:block;font-size:28px;color:#6ad9bc}table{border-collapse:collapse;width:100%;white-space:nowrap}
td,th{text-align:right;padding:12px;border-bottom:1px solid #26394a;font-variant-numeric:tabular-nums}td:first-child,th:first-child{text-align:left}tr:hover{background:#20374b}</style>
<b>KRNCISLM &nbsp; / &nbsp; V6 &nbsp; • &nbsp; ÖZEL RAPOR</b><h1>İşlem radarı</h1>"""
    output+=f'<p>Son tarama &nbsp; {now:%d.%m.%Y %H:%M} TSİ &nbsp; · &nbsp; Anlık kayıt kopyası</p><section>'
    for k,v in [('Açık sinyal',sum(not x.get('result') for x in rows)),('Güncel fiyat',health['fresh']),('Haber kaynağı',health['news']),('Bekleyen teslim',health['pending']),('Takip adayı',health.get('watch',0)),('Tarama arası',str(round(health['lag_seconds']/60))+' dk')]:
        output+=f'<article>{k}<strong>{v}</strong></article>'
    output+='</section>'
    selection=health.get('selection',{})
    if selection:
        daily=db.get('daily_reports',{}).get(str(now.date()),{})
        output+='<h2>Son seçim ve günlük hedef</h2><section>'
        for title,value in [('Günlük yayın',str(selection.get('daily',0))+' / 20'),('İncelenen grafik',selection.get('checked',0)),
            ('Farklı plan',selection.get('plans',0)),('Puanlanan',selection.get('scored',0)),
            ('İlk elemeyi geçen',selection.get('eligible',0)),('Son kontrolü geçen',selection.get('finalists',0)),
            ('Bugün karşılaştırılan',daily.get('total_plans',0)),('En az 20 planlı tur',daily.get('full_pools',0))]:
            output+=f'<article>{title}<strong>{escape(str(value))}</strong></article>'
        output+='</section><p>Koşullu planlar tetiklenmeden yayımlanmaz. Her turda aynı ürün ve grafik bir kez sayılır. Günlük toplamda aynı grafik farklı turlarda tekrar incelenebilir.</p>'
        output+='<h2>Son turdaki eleme nedenleri</h2><div><table><tr><th>Neden</th><th>Adet</th></tr>'
        for why,n in sorted(health.get('rejections',{}).items(),key=lambda x:-x[1]):
            output+=f'<tr><td>{escape(why.replace("_"," ").capitalize())}</td><td>{int(n)}</td></tr>'
        output+='</table></div>'
    output+=table('Yayınlanan sinyaller',[(k,[x for x in rows if x.get('closed') and day(x['closed'])>=date]) for k,date in [('Bugün',now.date()),('Bu hafta',now.date()-timedelta(days=now.weekday())),('Bu ay',now.date().replace(day=1))]])
    output+=table('Ürün sıralaması',groups(rows,'symbol'))+table('Piyasa koşulları',groups(rows,'regime'))
    for key,title in [('hour','Saat (TSİ)'),('sign','Yön (1 al, −1 sat)'),('topic','Haber'),('entry_mode','Giriş stratejisi')]:
        output+=table(title,groups(rows,key))
    for title,data in [('Yayın',rows),('Sessiz',[x for x in lab if not x.get('paired')])]:
        keys=sorted({key for x in data for key in x.get('flags',{})})
        output+=table(title+' • gösterge ve faktör karşılaştırması',[
            (key+label,[x for x in data if x.get('flags',{}).get(key) is value])
            for key in keys for label,value in [(' • evet',True),(' • hayır',False)]])
    output+=table('Sessiz denemeler',groups(lab,'lab'))+table('Yayın dışı fırsatlar',groups([x for x in lab if x.get('reason')=='Filtre veya sıralama'],'entry_mode'))
    missed=[x for x in db.get('missed',[]) if x['why']=='Filtre veya sıralama']
    output+=f'<p>Seçilmeyen adaylarda gözlenen hedef tarafı {sum(x["observed"]=="Hedef tarafı" for x in missed)} · Stop tarafı {sum(x["observed"]=="Stop tarafı" for x in missed)}. Örnek fiyatlar ilk temas sırasını kanıtlamaz.</p>'
    reviews=[x['review'] for x in rows if 'review' in x]
    output+=f'<h2>SL incelemesi</h2><p>İncelenen {len(reviews)} · Sonradan hedef görülen {sum(bool(x.get("later_tp")) for x in reviews)} · Girişe dönen {sum(bool(x.get("recovery")) for x in reviews)} · Kırılım gerisine dönen {sum(bool(x.get("false_break")) for x in reviews)}</p>'
    return output+'<p>Net R, ilk risk birimine göre maliyetli sonuçtur. Düşüş kapanmış kayıtlarla hesaplanır. Model USD bir örnek lot içindir. Eksik gözlemler ve belirsiz sonuçlar kazanç hesabına katılmaz. Çizgi veri olmadığını gösterir. Sessiz denemeler aynı adayı farklı hedeflerle ölçebilir. Gerçek emir verilmez.</p></html>'

if __name__=='__main__':
    from dotenv import load_dotenv
    import radar
    load_dotenv('radar.env')
    db=json.loads(radar.storage().decrypt(Path('radar.enc').read_bytes()))
    dest=Path.home()/'Islem_Radari_V6.html'
    with open(dest,'w',encoding='utf-8',opener=lambda path,flags:os.open(path,flags,0o600)) as f:f.write(report(db))
