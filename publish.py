import os,json,httpx
from strategy import US,TR_STOCK

WARNING='Yatırım tavsiyesi değildir.'

def number(x,digits):
    return f'{x:,.{digits}f}'.translate(str.maketrans(',.','.,'))

def stars(score):
    return 3 if score>=90 else 2 if score>=80 else 1 if score>=70 else 0

def horizon(r):
    if r.get('holding_days'):
        days=r['holding_days']
        return {1:'Kısa',3:'Orta',5:'Uzun'}[days]+f' ({days} işlem günü)'
    term=r['term']
    if term in ('3 ay','6 ay'):return term+'lık'
    eta=r.get('eta','')
    return term+(f' ({eta})' if eta else '')

def symbol_line(r):
    s=r['symbol']
    icon={'XAUUSD':'🥇','XAGUSD':'🥈','EURUSD':'💶','NASDAQ':'🇺🇸','DAX':'🇩🇪',
          'WTI':'🛢️','BRENT':'🛢️','NATGAS':'🔥'}.get(s,'🇹🇷' if s in TR_STOCK else '🇺🇸' if s in US else '📊')
    return f"{icon} {s} | "+('BUY ⬆️' if r['sign']==1 else 'SELL ⬇️')

def summary(r):
    event=r.get('event')
    up=r['sign']==1
    info={
        'Fed faiz artırımı':'Fed politika faizini yükseltti.',
        'Fed faiz indirimi':'Fed politika faizini düşürdü.',
        'ECB faiz artışı':'Avrupa Merkez Bankası faiz artırdı.',
        'ECB faiz indirimi':'Avrupa Merkez Bankası faiz indirdi.',
        'ABD enflasyonu yüksek':'ABD enflasyonu beklentilerin üzerinde açıklandı.',
        'ABD enflasyonu düşük':'ABD enflasyonu beklentilerin altında açıklandı.',
        'OPEC üretim kesintisi':'OPEC petrol üretimini azaltma kararı aldı.',
        'OPEC üretim artışı':'OPEC petrol üretimini artırdı.',
        'ABD ham petrol stokları':'ABD ham petrol stokları beklenenden fazla '+('azaldı.' if up else 'arttı.'),
        'TCMB':'TCMB politika faizini '+('indirdi.' if up else 'artırdı.'),
        'Bilanço':'Şirketin kârı beklentilerin '+('üzerinde kaldı.' if up else 'altında kaldı.'),
        'Sanayi talebi':'Gümüşe yönelik sanayi talebi '+('arttı.' if up else 'azaldı.'),
        'Arz kesintisi':'Petrol arzında kesinti bildirildi.'}
    return info.get(event,'')+(' Bu gelişme fiyatı destekleyebilir.' if up else ' Bu gelişme satış baskısını artırabilir.')

def caption(r):
    price=lambda k:number(r[k],r['digits']) if k in r else '—'
    score=r.get('score',0)
    body=(symbol_line(r)+'\n\n⏳ Vade: '+horizon(r)+
          f"\n\n🎯 Giriş: {price('entry')}\n🟢 TP: {price('tp')}\n🔴 SL: {price('sl')}"+
          f"\n\n🏆 İşlem Kalitesi: {score}/100 "+'⭐'*stars(score)+'\n\n')
    if r.get('holding_days'):
        from datetime import datetime
        from strategy import TR
        stamp=datetime.fromtimestamp(r['end'],TR).strftime('%d.%m.%Y %H:%M')
        extra='\n📅 Tahmini bitiş: '+stamp+' TSİ'
        if r.get('delayed'):extra+='\nGiriş gecikirse bitiş de kayar.'
        body=body.replace('\n\n🎯',extra+'\n\n🎯',1)
    if r.get('delayed'):
        from bist_feed import label
        body=body.replace('\n',' · '+label(r)+'\n',1)
    if r.get('event') and r.get('source_url'):
        body+='📰 Haber Özeti\n'+summary(r)+'\n\n🔗 Haber Kaynağı: '+r['source_url']
    else:body+='📊 Teknik Analiz'
    return body+f"\n\n🔻 Destek: {price('support')}\n🔺 Direnç: {price('resistance')}\n\n"+WARNING

def tp_message(r):
    return symbol_line(r)+'\n\n✅ TP oldu · '+number(r['tp'],r.get('digits',2))+'\n\n'+WARNING

def telegram(text,image=None,parent=None,target=None):
    data=dict(chat_id=target if target is not None else os.environ['RADAR_CHAT'])
    if parent:
        data['reply_parameters']=json.dumps(dict(message_id=parent,allow_sending_without_reply=False))
    method='sendPhoto' if image else 'sendMessage'
    data['caption' if image else 'text']=text
    import time
    for retry in range(4):
        try:
            res=httpx.post('https://api.telegram.org/bot'+os.environ['RADAR_TOKEN']+'/'+method,
                           data=data,files={'photo':('radar.png',image,'image/png')} if image else None,timeout=20)
        except (httpx.ConnectError,httpx.ConnectTimeout):
            if retry==3:raise
            time.sleep(2**retry)
            continue
        payload=res.json()
        if res.status_code==429 and retry<3:
            wait=payload.get('parameters',{}).get('retry_after',5)
            if 0<wait<=20:
                time.sleep(wait)
                continue
        item=payload.get('result',{})
        target=str(data['chat_id'])
        chat=item.get('chat',{})
        if (not payload.get('ok') or not isinstance(item.get('message_id'),int)
            or item['message_id']<=0 or target.casefold() not in (str(chat.get('id')),('@'+chat.get('username','')).casefold())):
            raise ValueError('Telegram delivery')
        if parent and item.get('reply_to_message',{}).get('message_id')!=parent:
            raise ValueError('Telegram reply')
        return item['message_id']

def mirror(text,image=None,parent=None):
    """Stage 2: separate Buffer organization/channel, disabled by default."""
    import base64
    auth={'Authorization':'Bearer '+os.environ['RADAR_BUFFER_KEY']}
    data={'channelId':os.environ['RADAR_X_CHANNEL'],'schedulingType':'automatic',
          'mode':'shareNow','text':text}
    if image:
        def b64(value):
            return base64.b64encode(value.encode()).decode()
        meta='filename '+b64('radar.png')+',organizationId '+b64(os.environ['RADAR_BUFFER_ORG'])
        upload=httpx.post('https://uploads.buffer.com/uploads',content=image,timeout=25,
            headers={**auth,'Tus-Resumable':'1.0.0','Content-Type':'application/offset+octet-stream',
                     'Upload-Length':str(len(image)),'Upload-Metadata':meta})
        upload.raise_for_status()
        asset=upload.json()
        if asset['status']!='ready':
            raise ValueError('Görsel hazır değil')
        data['assets']=[{'image':{'id':asset['id']}}]
        if len(text)>275:
            head=text.split('Gündem · ')[0].strip()+'\n'+WARNING
            if len(head)>275 or 'Gündem · ' not in text:
                head='\n'.join(text.splitlines()[:3])+'\n'+WARNING
            data['text']=head
            tail=text.split('Gündem · ')[-1].split('\nSüre tahminidir')[0]
            if 'Gündem · ' in text:
                parts=tail.splitlines()
                extra=parts[0][:140]+'\n'+parts[1]+'\n'+parts[-1]+'\n'+WARNING
                data['metadata']={'twitter':{'thread':[{'text':head,'assets':data['assets']},
                                                          {'text':extra}]}}
    query="""mutation Radar($input: CreatePostInput!) {
        createPost(input:$input) {
          ... on PostActionSuccess {post {id status}}
          ... on MutationError {message}
        }
    }"""
    res=httpx.post('https://api.buffer.com',headers=auth,timeout=25,
                   json={'query':query,'variables':{'input':data}})
    res.raise_for_status()
    return res.json()['data']['createPost']['post']['id']
