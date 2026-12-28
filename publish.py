import os,json,httpx
from strategy import TERMS
WARNING='Yatırım tavsiyesi değildir.'

def caption(r):
    def price(k):
        return f"{r[k]:.{r['digits']}f}"
    return (f"{r['symbol']} · {'BUY ⬆️' if r['sign']==1 else 'SELL ⬇️'} | {r['term'] if r['term'] in ('Kısa','Orta') else 'Uzun'} vade · {r['eta']}\n"
            f"Giriş {price('entry')} | TP {price('tp')} | SL {price('sl')}\n"
            f"{r.get('ref','Örnek')} · 1 örnek lot ×{r.get('unit',100)}\n"
            f"Teorik brüt {r['gain']:+.2f} / {r['loss']:+.2f} USD\n"
            f"{r.get('tf',TERMS[r['term']][0])} · 20 mumluk {'direnç' if r['sign']==1 else 'destek'} {price('level')} seviyesinde kırıldı. "
            f"EMA 20/50 uyumlu. RSI {r['rsi']:.1f}.\n"
            +('İki kaynakta aynı yön · '+r['event']+'\n' if r.get('event') else '')
            +('Gündem · '+r['news']+'\n' if r['news'] else '')+
            'Süre tahminidir. Masraflar hariç. Yalnız TP sonuçları paylaşılır.\n'+WARNING)

def telegram(text,image=None,parent=None):
    data=dict(chat_id=os.environ['RADAR_CHAT'])
    if parent:
        data['reply_parameters']=json.dumps(dict(message_id=parent,allow_sending_without_reply=False))
    method='sendPhoto' if image else 'sendMessage'
    data['caption' if image else 'text']=text
    res=httpx.post('https://api.telegram.org/bot'+os.environ['RADAR_TOKEN']+'/'+method,
                   data=data,files={'photo':('radar.png',image,'image/png')} if image else None,timeout=20)
    return res.json()['result']['message_id']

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
