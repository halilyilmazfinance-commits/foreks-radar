from PIL import Image, ImageDraw, ImageFont
from strategy import TR, TERMS, ema
from datetime import datetime
import io, os
from functools import lru_cache

GOLD='#fac978'
UP='#38dfb5'
DOWN='#ff7285'
WHITE='#f0f6ff'
LIGHT='#a6bdd5'
BLUE='#7db6ff'
PANEL='#102136'
GRID='#233a50'

@lru_cache(maxsize=64)
def font(n,bold):
    name=('arialbd.ttf' if bold else 'arial.ttf') if os.name=='nt' else (
        'DejaVuSans-Bold.ttf' if bold else 'DejaVuSans.ttf')
    return ImageFont.truetype(name,n)

def draw(r,bars,demo=False):
    img=Image.new('RGB',(1500,1460),'#081523')
    pen=ImageDraw.Draw(img)
    def label(x,y,s,n=26,col=WHITE,bold=False,anchor='lm',width=1450):
        while n>13 and pen.textlength(s,font=font(n,bold))>width:n-=1
        pen.text((x,y),s,font=font(n,bold),fill=col,anchor=anchor)
    def line(x1,y1,x2,y2,col,width=2):
        pen.line([(x1,y1),(x2,y2)],col,width)
    def num(x):return f"{x:.{r['digits']}f}"
    d=r['sign']
    color=UP if d==1 else DOWN
    tf=r.get('tf',TERMS[r['term']][0])
    fmt=lambda t,pattern:datetime.fromtimestamp(t,TR).strftime(pattern)
    scale='%m/%Y' if tf in ('W1','MN1') else '%d.%m.%y' if tf=='D1' else '%d.%m  %H:%M'
    if r.get('version')==6:
        from v6 import fmt as axes_label
        label(52,48,'V6   /   '+r['entry_mode']+'    •    '+axes_label(r),23,GOLD,True,width=740)
    else:label(52,48,'KRNCISLM    /    TEKNİK ANALİZ',26,GOLD,True)
    label(1450,48,('ÖRNEK VERİ' if demo else r.get('ref','Referans'))+'    •    '+fmt(r['start'],'%d.%m.%Y   %H:%M')+' TSİ',24,LIGHT,anchor='rm')
    label(50,127,r['symbol'],64,WHITE,True,width=390)
    pen.rounded_rectangle((472,86,735,165),16,'#113b37' if d==1 else '#422637')
    label(496,125,'AL' if d==1 else 'SAT',43,color,True)
    pen.polygon([(680+dx,125+d*dy) for dx,dy in [(0,-23),(22,0),(8,0),(8,22),(-8,22),(-8,0),(-22,0)]],fill=color)
    term=r['term'] if r['term'] in ('Kısa','Orta') else 'Uzun'
    label(1450,126,f"{term} vade   /   {r['eta']}   /   {tf}",34,WHITE,True,'rm',670)
    pen.rounded_rectangle((40,198,1460,1050),22,PANEL)
    c=[b[4] for b in bars]
    bs=bars[-64:]
    lines=[ema(c,n)[-64:] for n in (20,50)]
    levels=[('tp',UP,'TP'),('entry',WHITE,'GİRİŞ'),('sl',DOWN,'SL')]
    ceiling=max(b[2] for b in bs[-21:-1])
    floor=min(b[3] for b in bs[-21:-1])
    label(70,240,'EMA 20',23,GOLD,True)
    label(221,240,'EMA 50',23,BLUE,True)
    label(410,240,'20 mum  /  Destek  '+num(floor)+'     Direnç  '+num(ceiling),23,LIGHT,width=680)
    label(1425,240,'ATR 14   '+num(r['atr']),23,LIGHT,True,'rm',300)
    top=max(max(b[2] for b in bs),r['tp'],r['sl'],*map(max,lines))
    bot=min(min(b[3] for b in bs),r['tp'],r['sl'],*map(min,lines))
    y=lambda p:790-478*(p-bot)/(top-bot)
    x=lambda i:85+15.4*i
    for i in range(7):
        v=bot+(top-bot)*i/6
        line(68,y(v),1200,y(v),GRID)
        if all(abs(y(v)-y(r[k]))>48 for k,_,_ in levels):
            label(1424,y(v),num(v),21,LIGHT,anchor='rm')
    for i in range(0,64,12):
        line(x(i),288,x(i),985,GRID,1)
        label(max(x(i),137),1017,fmt(bs[i][0],scale),19,LIGHT,anchor='mm')
    if r.get('version') in (5,6):
        for band,col in [('supply','#442939'),('demand','#113b3b')]:
            low,high=r[band]
            pen.rectangle((x(43),y(min(top,high)),x(63)+6,y(max(bot,low))),fill=col)
    for price,col in ((ceiling,'#885664'),(floor,'#247268')):
        for i in range(42,73):
            line(x(i),y(price),x(i)+9,y(price),col,3)
    for i,(_,o,h,l,cl,_) in enumerate(bs):
        col=UP if cl>=o else DOWN
        line(x(i),y(h),x(i),y(l),col,2)
        a,b=sorted((y(o),y(cl)))
        pen.rectangle((x(i)-4,a,x(i)+4,max(a+2,b)),fill=col)
    for data,col in zip(lines,[GOLD,BLUE]):
        pen.line([(x(i),y(p)) for i,p in enumerate(data)],col,3)
    # Connect only confirmed local swing lows/highs. No extrapolation beyond the last close.
    j=3 if d==1 else 2
    pivots=[i for i in range(3,61) if d*bs[i][j]<min(d*bs[k][j] for k in range(i-3,i+4) if k!=i)]
    if len(pivots)>1:
        last=pivots[-1]
        for first in reversed(pivots[:-1]):
            slope=(bs[last][j]-bs[first][j])/(last-first)
            if last-first>=8 and slope*d>0 and all(d*(bs[k][j]-bs[first][j]-slope*(k-first))>=-.05*r['atr'] for k in range(first,last+1)):
                line(x(first),y(bs[first][j]),x(last),y(bs[last][j]),LIGHT,3)
                for k in [first,last]:
                    xx,yy=x(k),y(bs[k][j])
                    pen.ellipse((xx-5,yy-5,xx+5,yy+5),fill=WHITE)
                break
    for key,fill in [('tp','#16483f'),('sl','#502b3d')]:
        a,b=sorted((y(r['entry']),y(r[key])))
        pen.rectangle((1070,a,1200,b),fill=fill)
    ordered=sorted(levels,key=lambda z:y(r[z[0]]))
    center=max(362,min(736,y(r['entry'])))
    for i,(key,col,title) in enumerate(ordered):
        yy=y(r[key])
        label_y=[min(yy,center-58),center,max(yy,center+58)][i]
        line(1058,yy,1200,yy,col,3)
        line(1200,yy,1222,label_y,col,2)
        pen.rounded_rectangle((1222,label_y-23,1440,label_y+23),8,col)
        label(1331,label_y,title+'  '+num(r[key]),22,'#081523',True,'mm',204)
    line(68,835,1430,835,GRID)
    def momentum(i):
        diffs=[c[k]-c[k-1] for k in range(i-13,i+1)]
        return 100*sum(max(0,v) for v in diffs)/(sum(map(abs,diffs)) or 1)
    ry=lambda v:987-1.42*v
    for v in (30,50,70):
        line(70,ry(v),1080,ry(v),GRID if v==50 else '#3a5069')
        label(1098,ry(v),str(v),18,LIGHT)
    pen.line([(x(i),ry(momentum(len(c)-64+i))) for i in range(64)],'#c5a7ff',3)
    label(1418,889,'RSI 14',22,LIGHT,True,'rm')
    label(1418,943,f"{r['rsi']:.1f}",42,'#cebcff',True,'rm')
    for i,(key,title,col) in enumerate([('entry','GİRİŞ',WHITE),('tp','HEDEF  /  TP',UP),('sl','STOP  /  SL',DOWN)]):
        left=40+480*i
        pen.rounded_rectangle((left,1075,left+460,1212),16,PANEL)
        label(left+25,1112,title,23,col,True)
        label(left+25,1170,num(r[key]),43,col,True,width=414)
    if r.get('version') in (5,6):
        label(50,1256,f"{r['grade']}  {r['score']}/100   •   {r['regime']}   •   Risk/getiri  1/{r['rr']:.2f}   •   ADX  {r['adx']:.1f}",32,GOLD,True,width=1390)
        label(50,1311,'Likidite bölgeleri   /   Talep  '+' – '.join(map(num,r['demand']))+'     Arz  '+' – '.join(map(num,r['supply'])),25,WHITE,True,width=1390)
        context=r.get('event') or ' · '.join(k+(' uyumlu' if v==d else ' ters') for k,v in r['drivers'].items()) or 'Yön teyidi yok'
        label(50,1360,('EMA 20/50 ↑   •   ' if lines[0][-1]>lines[1][-1] else 'EMA 20/50 ↓   •   ')+'Temel görünüm   /   '+context,24,LIGHT,width=1390)
    else:
        label(50,1266,('Direnç üzerinde kapanış' if d==1 else 'Destek altında kapanış')+'   •   Kırılım seviyesi  '+num(r['level']),29,WHITE,True)
        label(50,1331,f"1 örnek lot  ×{r.get('unit',100)}   /   Brüt senaryo     TP  {r['gain']:+.2f} USD      SL  {r['loss']:+.2f} USD",27,LIGHT,True)
    label(50,1410,'Masraflar hariç. Yalnız TP sonuçları paylaşılır. Yatırım tavsiyesi değildir.',24,LIGHT)
    buf=io.BytesIO()
    img.save(buf,'PNG')
    return buf.getvalue()
