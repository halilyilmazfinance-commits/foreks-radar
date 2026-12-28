from PIL import Image,ImageDraw,ImageFont
from strategy import TR,TERMS,ema
from datetime import datetime
import io,os
GOLD='#f4ca77'
UP='#2bd6ad'
DOWN='#ff7280'
WHITE='#f4f8ff'
LIGHT='#a3b7ce'
BLUE='#79adff'

def draw(r,bars,demo=False):
    img=Image.new('RGB',(1440,1120),'#091424')
    pen=ImageDraw.Draw(img)
    def label(x,y,s,n=26,col=WHITE,bold=False,anchor='lm'):
        name=('arialbd.ttf' if bold else 'arial.ttf') if os.name=='nt' else (
            'DejaVuSans-Bold.ttf' if bold else 'DejaVuSans.ttf')
        pen.text((x,y),s,font=ImageFont.truetype(name,n),fill=col,anchor=anchor)
    def line(a,b,col,width=2):
        pen.line([a,b],col,width)
    def num(x):
        return f"{x:.{r['digits']}f}"
    d=r['sign']
    color=UP if d==1 else DOWN
    fmt=lambda t:datetime.fromtimestamp(t,TR).strftime('%d.%m  %H:%M')
    label(50,50,'FOREKS  /  RADAR     +     '+('ÖRNEK VERİ' if demo else 'REFERANS FİYAT'),26,GOLD,True)
    label(1390,50,fmt(r['start'])+' TSİ',26,LIGHT,anchor='rm')
    label(50,125,r['symbol'],64,WHITE,True)
    label(495,125,'ALIŞ' if d==1 else 'SATIŞ',46,color,True)
    label(1390,125,f"{r['term'] if r['term'] in ('Kısa','Orta') else 'Uzun'} vade   /   {r['eta']}   /   {TERMS[r['term']][0]}",32,WHITE,True,'rm')
    pen.rounded_rectangle((40,192,1400,780),22,'#101f34')
    c=[b[4] for b in bars]
    lines=[ema(c,n)[-64:] for n in (20,50)]
    bs=bars[-64:]
    top=max(max(b[2] for b in bs),r['tp'],r['sl'],*map(max,lines))
    bot=min(min(b[3] for b in bs),r['tp'],r['sl'],*map(min,lines))
    y=lambda p:697-440*(p-bot)/(top-bot)
    x=lambda i:75+15*i
    for i in range(6):
        v=bot+(top-bot)*i/5
        line((60,y(v)),(1130,y(v)),'#233956')
        label(1370,y(v),num(v),21,LIGHT,anchor='rm')
    for i in range(0,64,14):
        label(x(i),743,fmt(bs[i][0]),18,LIGHT)
    for i,(_,o,h,l,cl,_) in enumerate(bs):
        col=UP if cl>=o else DOWN
        line((x(i),y(h)),(x(i),y(l)),col)
        line((x(i),y(o)),(x(i),y(cl)+.1),col,9)
    for data,col in zip(lines,[GOLD,BLUE]):
        pen.line([(x(i),y(p)) for i,p in enumerate(data)],col,3)
    for i in range(42,69):
        line((x(i),y(r['level'])),(x(i)+7,y(r['level'])),LIGHT)
    for key,col in [('tp',UP),('sl',DOWN)]:
        yy=y(r[key])
        pen.rectangle((1035,min(yy,y(r['entry'])),1130,max(yy,y(r['entry']))),
                      '#15443f' if key=='tp' else '#492c3c')
        line((x(43),yy),(1130,yy),col,3)
        label(1082,yy+(-17 if yy<y(r['entry']) else 17),key.upper(),20,col,True,'mm')
    line((1010,y(r['entry'])),(1130,y(r['entry'])),WHITE,3)
    label(55,815,'EMA 20',23,GOLD,True)
    label(205,815,'EMA 50',23,BLUE,True)
    label(385,815,'Kırılım  '+num(r['level']),24,LIGHT)
    label(1390,815,f"RSI  {r['rsi']:.1f}      ATR  {num(r['atr'])}      Hacim¹  {r['vol']:.2f}×",24,LIGHT,anchor='rm')
    for i,(key,title,col) in enumerate([('entry','GİRİŞ',WHITE),('tp','HEDEF  /  TP',UP),('sl','STOP  /  SL',DOWN)]):
        left=40+460*i
        pen.rounded_rectangle((left,855,left+440,985),15,'#14263c')
        label(left+24,889,title,22,col,True)
        label(left+24,946,num(r[key]),39,col,True)
    label(50,1030,f"Örnek lot  •  Brüt senaryo     TP  {r['gain']:+.2f} USD      SL  {r['loss']:+.2f} USD",28,WHITE,True)
    label(50,1080,'¹ Veri yoksa 1×. Yalnız TP sonuçları paylaşılır. Yatırım tavsiyesi değildir.',24,LIGHT)
    buf=io.BytesIO()
    img.save(buf,'PNG')
    return buf.getvalue()
