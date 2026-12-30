# Quarteirao Zero na internet: entrega o jogo e cuida da sala, uma so e sempre aberta. so usa o que ja vem no Python.
# variaveis: PORT (8000), SENHA (para entrar no site; quem recebe o link de convite nao precisa dela), MAX_JOGADORES (8), CONTAGEM (15 segundos antes da onda 1)
import asyncio,base64,gzip,hashlib,hmac,html,json,os,re,secrets,sys,time
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import parse_qs
AQUI=os.path.dirname(os.path.abspath(__file__)); SITE=os.path.join(AQUI,'site')
PORTA=int(os.environ.get('PORT') or 8000); SENHA=os.environ.get('SENHA') or ''; TETO=max(1,min(8,int(os.environ.get('MAX_JOGADORES') or 8))); CONTAGEM=max(3,min(120,int(os.environ.get('CONTAGEM') or 15))); LIM=24*1024
if not SENHA: SENHA=secrets.token_urlsafe(9); print('Variavel SENHA vazia. Senha sorteada para esta execucao:',SENHA,flush=True)
SEGREDO=hashlib.sha256(('quarteirao'+SENHA).encode()).digest(); PASSE=hmac.new(SEGREDO,b'passe',hashlib.sha256).hexdigest(); CONVITE=hmac.new(SEGREDO,b'convite',hashlib.sha256).hexdigest()[:20]
TIPO={'.html':'text/html; charset=utf-8','.js':'text/javascript; charset=utf-8','.json':'application/json','.jpg':'image/jpeg','.bin':'application/octet-stream'}
arq={}; pag={}; tenta={}; conexoes=0
def vezes(ip,que,maximo,seg):
    # ainda pode? conta quantas vezes este endereco fez isto na ultima janela de tempo
    a=time.time(); l=[t for t in tenta.get((ip,que),[]) if a-t<seg]; ok=len(l)<maximo
    if ok:l.append(a)
    tenta[(ip,que)]=l; return ok
class Sala:
    # uma so, sempre aberta. olham: quem esta no menu. gente: quem entrou, por vaga. mestre: a vaga que comanda os zumbis
    def __init__(s,maximo,conta): s.max=maximo; s.conta=conta; s.gente={}; s.olham=set(); s.mestre=None; s.fase='vazia'; s.onda=0; s.vez=0; s.link=''; s.quer=None; s.bom=0; s.tq=0; s.troca=0
    def avisa(s,**o):
        for u in list(s.gente.values()): u.manda('s'+json.dumps(o))
    def resumo(s): return 's'+json.dumps({'t':'sala','max':s.max,'fase':s.fase,'onda':s.onda,'gente':[[n,s.gente[n].nome] for n in sorted(s.gente)],'link':s.link})
    def conta_fora(s):
        t=s.resumo()
        for u in list(s.olham): u.manda(t)
    def entra(s,u,nome):
        n=next((i for i in range(s.max) if i not in s.gente),None)
        if n is None: u.manda('s'+json.dumps({'t':'cheia'})); return
        s.vez+=1; u.n=n; u.vez=s.vez; u.ult=time.time(); u.na=0; u.nome=re.sub(r'[\x00-\x1f\u200b-\u200f\u202a-\u202e]','',str(nome)).strip()[:16] or f'Jogador {n+1}'
        s.olham.discard(u); s.gente[n]=u
        if s.mestre is None: s.mestre=n; s.fase='conta'; s.onda=0
        u.manda('s'+json.dumps({'t':'oi','eu':n,'max':s.max,'mestre':s.mestre,'conta':s.conta,'quem':[i for i in s.gente if i!=n]}))
        for i,v in list(s.gente.items()):
            if i!=n: v.manda('s'+json.dumps({'t':'entrou','n':n}))
        s.conta_fora()
    def sai(s,u):
        if u.n is None or s.gente.get(u.n) is not u: return
        n=u.n; del s.gente[n]; u.n=None
        if not s.gente: s.mestre=None; s.fase='vazia'; s.onda=0          # ninguem: volta para o comeco
        elif s.mestre==n: s.mestre=s.melhor(s.gente)
        s.quer=None; s.bom=0
        s.avisa(t='saiu',n=n,mestre=s.mestre); s.conta_fora()
    # demora de cada um ate aqui (ms) mais um peso se o PC nao da conta do jogo. sem medida ainda: conta como 200
    def custo(s,i):
        v=s.gente[i]; return v.ms+max(0,45-v.fps)*8 if v.na>=5 else 200
    def melhor(s,l): return min(l,key=lambda i:(s.custo(i)//40,s.gente[i].vez))
    def vigia(s):
        # o mestre parou de falar e os outros continuam: passa o comando adiante
        a=time.time(); m=s.gente.get(s.mestre); l=[i for i,v in s.gente.items() if i!=s.mestre and a-v.ult<2]
        if m and a-m.ult>7 and l: s.mestre=s.melhor(l); s.quer=None; s.bom=0; s.troca=a; s.avisa(t='mestre',n=s.mestre); return
        # alguem com conexao ou PC bem melhor: pede ao mestre que passe o comando na primeira folga
        if s.quer is not None and a-s.tq>40: s.quer=None
        l=[i for i in l if s.gente[i].na>=5 and a-s.gente[i].tp<4]
        if not m or m.na<5 or not l or s.quer is not None or a-s.troca<60: return
        n=min(l,key=s.custo); s.bom=s.bom+1 if s.custo(s.mestre)-s.custo(n)>40 and s.custo(s.mestre)>1.35*s.custo(n) else 0
        if s.bom>=3: s.bom=0; s.quer=n; s.tq=a; m.manda('s'+json.dumps({'t':'passa','n':n}))
    def recebe(s,u,t):
        a=time.time()
        if a-u.tq>1: u.tq=a; u.cota=0
        u.cota+=1
        if u.cota>400 or len(t)<2: return
        if u.n is None:                               # no menu: so pode pedir para entrar
            if t[0]=='{' and json.loads(t).get('entra'): s.entra(u,json.loads(t).get('nome',''))
            return
        u.ult=a
        if t[0]=='s':
            o=json.loads(t[1:])
            if o.get('sai'): s.sai(u); s.olham.add(u); u.manda(s.resumo())
            elif 'pi' in o:                           # medida de ping: devolve na hora, com a de todos
                u.tp=a; u.na+=1; u.ms=max(0,min(9999,int(o.get('ms') or 0))); u.fps=max(1,min(240,int(o.get('q') or 60))); u.manda('s'+json.dumps({'t':'po','i':int(o['pi']),'ms':[[i,v.ms] for i,v in s.gente.items() if v.na>1]}))
            elif 'passa' in o:
                if u.n==s.mestre and s.quer is not None and o['passa']==s.quer and s.quer in s.gente: s.mestre=s.quer; s.troca=a; s.avisa(t='mestre',n=s.mestre)
                else: u.manda('s'+json.dumps({'t':'mestre','n':s.mestre}))
                s.quer=None
            elif u.n==s.mestre and o.get('fase') in('conta','jogo'): s.fase=o['fase']; s.onda=max(0,min(999,int(o.get('onda') or 0))); s.conta_fora()
            return
        solto=t[1]=='~'; al=t[0]; msg=str(u.n)+t[2 if solto else 1:]
        for i,v in list(s.gente.items()):
            if i!=u.n and (al=='*' or al==str(i)): v.manda(msg,1,solto)
class Um:
    def __init__(s,w): s.w=w; s.n=None; s.nome=''; s.vez=0; s.ult=0; s.cota=0; s.tq=time.time(); s.ms=0; s.fps=60; s.na=0; s.tp=0
    def manda(s,txt,op=1,solto=False):
        try:
            tr=s.w.transport
            if tr.is_closing(): return
            f=tr.get_write_buffer_size()
            if solto and f>32768: return          # internet do amigo atrasou: pula posicoes velhas
            if f>4_000_000: tr.abort(); return
            b=txt.encode() if isinstance(txt,str) else txt; n=len(b)
            s.w.write(bytes([0x80|op])+(bytes([n]) if n<126 else b'\x7e'+n.to_bytes(2,'big') if n<65536 else b'\x7f'+n.to_bytes(8,'big'))+b)
        except Exception: pass
async def le(r):
    a,b=await r.readexactly(2); n=b&127
    if n==126: n=int.from_bytes(await r.readexactly(2),'big')
    elif n==127: n=int.from_bytes(await r.readexactly(8),'big')
    if n>LIM or not b&128: raise ValueError('mensagem')
    m=await r.readexactly(4); d=await r.readexactly(n); k=(m*(n//4+1))[:n]
    return a&0x80,a&15,(int.from_bytes(d,'big')^int.from_bytes(k,'big')).to_bytes(n,'big') if n else b''
async def conversa(r,w,cab):
    u=Um(w)
    w.write(('HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Accept: '+base64.b64encode(hashlib.sha1((cab['sec-websocket-key']+'258EAFA5-E914-47DA-95CA-C5AB0DC85B11').encode()).digest()).decode()+'\r\n\r\n').encode())
    S.olham.add(u); u.manda(S.resumo())
    try:
        junta=b''
        while True:
            fim,op,d=await asyncio.wait_for(le(r),25)
            if op==8: break
            if op==9: u.manda(d,10); continue
            if op==10: continue
            junta+=d
            if len(junta)>LIM: break
            if not fim: continue
            t=junta.decode('utf8'); junta=b''; S.recebe(u,t)
    except (asyncio.IncompleteReadError,asyncio.TimeoutError,ConnectionError,ValueError,OSError,AttributeError,TypeError): pass
    finally: S.olham.discard(u); S.sai(u)
S=Sala(TETO,CONTAGEM)
def pagina(corpo,titulo='Quarteirão Zero'):
    return ('<!DOCTYPE html><html lang="pt-BR"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="robots" content="noindex"><title>'+titulo+'</title><style>'
    '*{box-sizing:border-box;margin:0}body{min-height:100vh;display:flex;align-items:center;padding:8vw 6vw;background:#17161f;color:#f3eee4;font:17px/1.5 "Segoe UI",system-ui,sans-serif}main{width:min(460px,100%)}h1{font-size:54px;line-height:1;font-weight:800;letter-spacing:-.02em;margin-bottom:14px}p{color:#d6d0c6;margin-bottom:22px}'
    'button,.b{display:block;width:100%;text-align:center;text-decoration:none;font:700 18px "Segoe UI",system-ui,sans-serif;padding:14px 30px;border:0;border-radius:6px;background:#d8512f;color:#fff;cursor:pointer;margin-bottom:12px}button:hover{background:#ea6542}.b{background:#4a4656}.b:hover{background:#5b5669}:focus-visible{outline:3px solid #fff;outline-offset:3px}'
    'label{display:block;margin-bottom:6px;color:#d6d0c6}input{width:100%;font:17px "Segoe UI",system-ui,sans-serif;padding:12px 14px;margin-bottom:14px;border:1px solid rgba(255,255,255,.22);border-radius:6px;background:rgba(0,0,0,.35);color:#fff}.e{color:#ff9a80}</style></head><body><main><h1>Quarteirão Zero</h1>'+corpo+'</main></body></html>').encode()
def pede_senha(erro=''): return pagina('<p>Digite a senha para entrar. Se você recebeu um link de convite, use o link: ele não pede senha.</p>'+(f'<p class="e">{html.escape(erro)}</p>' if erro else '')+'<form method="post" action="/entrar"><label for="s">Senha</label><input id="s" name="senha" type="password" autocomplete="current-password" autofocus required><button>Entrar</button></form>')
async def pede(r,w):
    global conexoes
    conexoes+=1
    try:
        if conexoes>600: return
        while True:
            c=(await asyncio.wait_for(r.readuntil(b'\r\n\r\n'),60)).decode('latin1').split('\r\n'); met,url,_=c[0].split(' ',2)
            cab={k.strip().lower():v.strip() for k,v in (l.split(':',1) for l in c[1:] if ':' in l)}; url=url.split('?')[0]
            host=cab.get('host',''); seguro=cab.get('x-forwarded-proto','').split(',')[0].strip()=='https'; proto='https' if seguro else 'http'
            ip=(cab.get('x-forwarded-for') or str((w.get_extra_info('peername') or ['?'])[0])).split(',')[-1].strip()[:64]
            def resp(st,corpo=b'',**h):
                w.write((f'HTTP/1.1 {st}\r\nContent-Length: {len(corpo)}\r\nX-Robots-Tag: noindex, nofollow\r\nReferrer-Policy: same-origin\r\nX-Content-Type-Options: nosniff\r\nX-Frame-Options: DENY\r\n'+''.join(f'{k.replace("_","-")}: {v}\r\n' for k,v in h.items())+'\r\n').encode()+(b'' if met=='HEAD' else corpo))
            def tela(b,st='200 OK',**h): resp(st,b,Content_Type=TIPO['.html'],Cache_Control='no-store',**h)
            def jogo(**h):
                b,z,e=pag['jogo']
                if 'gzip' in cab.get('accept-encoding',''): resp('200 OK',z,Content_Type=TIPO['.html'],Content_Encoding='gzip',Cache_Control='private, no-store',Vary='Accept-Encoding',**h)
                else: resp('200 OK',b,Content_Type=TIPO['.html'],Cache_Control='private, no-store',**h)
            bis=f'passe={PASSE}; Path=/; Max-Age=2592000; HttpOnly; SameSite=Lax'+('; Secure' if seguro else '')
            tem=hmac.compare_digest((re.search(r'(?:^|;\s*)passe=([0-9a-f]+)',cab.get('cookie','')) or [0,''])[1],PASSE)
            if not re.fullmatch(r'[A-Za-z0-9.\-\[\]:]{1,120}',host): resp('400 Bad Request'); break
            propria=re.sub(r'^https?://','',cab.get('origin',''))==host
            sala=re.fullmatch(r'/s/([\w-]{8,40})/',url)
            if met=='POST':
                n=int(cab.get('content-length') or 0)
                if n>2000 or not propria: resp('403 Forbidden'); break
                corpo=(await asyncio.wait_for(r.readexactly(n),10)).decode('utf8','replace')
                if url=='/entrar':
                    if not vezes(ip,'senha',8,600): tela(pede_senha('Muitas tentativas. Espere 10 minutos.'),'429 Too Many Requests')
                    elif hmac.compare_digest((parse_qs(corpo).get('senha') or [''])[0].encode(),SENHA.encode()): tenta.pop((ip,'senha'),None); resp('303 See Other',Location='/',Set_Cookie=bis)
                    else: tela(pede_senha('Senha errada.'),'401 Unauthorized')
                else: resp('303 See Other',Location='/')
            elif met not in('GET','HEAD'): resp('405 Method Not Allowed'); break
            elif url=='/saude': resp('200 OK',b'ok',Content_Type='text/plain')
            elif url=='/ws':
                if not tem or not propria or cab.get('upgrade','').lower()!='websocket' or 'sec-websocket-key' not in cab or len(S.olham)>=64: resp('403 Forbidden'); break
                S.link=f'{proto}://{host}/s/{CONVITE}/'; await conversa(r,w,cab); break
            elif sala:                            # quem tem o link de convite entra sem senha
                if hmac.compare_digest(sala[1].encode(),CONVITE.encode()): resp('303 See Other',Location='/',Set_Cookie=bis,Cache_Control='no-store')
                else: tela(pagina('<p>Este convite não vale mais. Peça um link novo para quem te chamou.</p><a class="b" href="/">Ir para o início</a>'),'404 Not Found')
            elif url.startswith('/a/') and url[3:] in arq:
                b,z,t=arq[url[3:]]
                if not tem: resp('403 Forbidden')
                elif z and 'gzip' in cab.get('accept-encoding',''): resp('200 OK',z,Content_Type=t,Content_Encoding='gzip',Cache_Control='private, max-age=31536000, immutable',Vary='Accept-Encoding')
                else: resp('200 OK',b,Content_Type=t,Cache_Control='private, max-age=31536000, immutable')
            elif url=='/':
                if tem: jogo()
                else: tela(pede_senha())
            elif url=='/jogar/': resp('303 See Other',Location='/')
            else: tela(pagina('<p>Não há nada neste endereço.</p><a class="b" href="/">Ir para o início</a>'),'404 Not Found')
            await asyncio.wait_for(w.drain(),300)
    except Exception: pass
    finally:
        conexoes-=1
        try: w.close()
        except Exception: pass
async def pulso():
    vez=0
    while True:
        await asyncio.sleep(2); a=time.time(); vez+=1; S.vigia()
        if vez%4: continue
        for u in[*S.gente.values(),*S.olham]: u.manda(b'',9)
        for k,l in list(tenta.items()):
            if not l or a-l[-1]>900: tenta.pop(k,None)
def carrega():
    def um(n):
        b=open(os.path.join(SITE,'a',n),'rb').read(); e=os.path.splitext(n)[1]; z=gzip.compress(b,6) if e!='.jpg' else None; return n,(b,z if z and len(z)<len(b)*.95 else None,TIPO.get(e,TIPO['.bin']))
    with ThreadPoolExecutor(4) as ex: arq.update(ex.map(um,os.listdir(os.path.join(SITE,'a'))))
    b=open(os.path.join(SITE,'jogo.html'),'rb').read(); pag['jogo']=(b,gzip.compress(b,9),None)
async def main():
    carrega(); s=await asyncio.start_server(pede,os.environ.get('HOST') or '0.0.0.0',PORTA,limit=65536); print(f'Quarteirao Zero no ar na porta {PORTA} ({sum(len(z or b) for b,z,_ in arq.values())/1e6:.0f} MB na primeira visita)',flush=True)
    p=asyncio.create_task(pulso())
    async with s: await s.serve_forever()
if __name__=='__main__':
    try: asyncio.run(main())
    except KeyboardInterrupt: pass
