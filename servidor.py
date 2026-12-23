# Quarteirao Zero na internet: entrega o jogo e cuida das salas (de 2 a 8 pessoas; quem cria escolhe). so usa o que ja vem no Python.
# variaveis: PORT (8000), SENHA (para entrar no site; quem recebe o link de uma sala nao precisa dela), MAX_SALAS (20), MAX_JOGADORES (8, o maior limite que se pode escolher)
import asyncio,base64,gzip,hashlib,hmac,html,json,os,re,secrets,sys,time
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import parse_qs
AQUI=os.path.dirname(os.path.abspath(__file__)); SITE=os.path.join(AQUI,'site')
PORTA=int(os.environ.get('PORT') or 8000); SENHA=os.environ.get('SENHA') or ''; MAX_SALAS=int(os.environ.get('MAX_SALAS') or 20); TETO=max(2,min(8,int(os.environ.get('MAX_JOGADORES') or 8))); LIM=24*1024; VAZIA=600
if not SENHA: SENHA=secrets.token_urlsafe(9); print('Variavel SENHA vazia. Senha sorteada para esta execucao:',SENHA,flush=True)
SEGREDO=hashlib.sha256(('quarteirao'+SENHA).encode()).digest(); PASSE=hmac.new(SEGREDO,b'passe',hashlib.sha256).hexdigest()
TIPO={'.html':'text/html; charset=utf-8','.js':'text/javascript; charset=utf-8','.json':'application/json','.jpg':'image/jpeg','.bin':'application/octet-stream'}
salas={}; arq={}; pag={}; tenta={}; conexoes=0
def vezes(ip,que,maximo,seg):
    # ainda pode? conta quantas vezes este endereco fez isto na ultima janela de tempo
    a=time.time(); l=[t for t in tenta.get((ip,que),[]) if a-t<seg]; ok=len(l)<maximo
    if ok:l.append(a)
    tenta[(ip,que)]=l; return ok
class Sala:
    def __init__(s,maximo): s.max=maximo; s.chave=secrets.token_urlsafe(12); s.dono=secrets.token_urlsafe(18); s.gente={}; s.vazia=time.time()
    def avisa(s,**o):
        for u in list(s.gente.values()): u.manda('s'+json.dumps(o))
class Um:
    def __init__(s,w): s.w=w; s.n=None; s.cota=0; s.tq=time.time()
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
async def conversa(r,w,cab,S,link):
    u=Um(w); g=S.gente
    w.write(('HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Accept: '+base64.b64encode(hashlib.sha1((cab['sec-websocket-key']+'258EAFA5-E914-47DA-95CA-C5AB0DC85B11').encode()).digest()).decode()+'\r\n\r\n').encode())
    try:
        junta=b''
        while True:
            fim,op,d=await asyncio.wait_for(le(r),40)
            if op==8: break
            if op==9: u.manda(d,10); continue
            if op==10: continue
            junta+=d
            if len(junta)>LIM: break
            if not fim: continue
            t=junta.decode('utf8'); junta=b''
            if u.n is None:                       # primeira mensagem: quem e
                o=json.loads(t)
                if secrets.compare_digest(str(o.get('dono','')).encode(),S.dono.encode()):
                    v=g.pop(0,None); n=0
                    if v: v.manda('s'+json.dumps({'t':'outra'})); v.w.close()
                else:
                    n=next((i for i in range(1,S.max) if i not in g),None)
                    if n is None: u.manda('s'+json.dumps({'t':'cheia','max':S.max})); await asyncio.sleep(.3); break
                u.n=n; g[n]=u; S.vazia=None
                u.manda('s'+json.dumps({'t':'oi','eu':n,'max':S.max,'quem':[i for i in g if i!=n],'link':link if n==0 else None,'local':False,'lan':False}))
                for i,v in list(g.items()):
                    if i!=n: v.manda('s'+json.dumps({'t':'entrou','n':n}))
                continue
            ag=time.time()
            if ag-u.tq>1: u.tq=ag; u.cota=0
            u.cota+=1
            if u.cota>400 or len(t)<2: continue
            solto=t[1]=='~'; al=t[0]; msg=str(u.n)+t[2 if solto else 1:]
            for i,v in list(g.items()):
                if i!=u.n and (al=='*' or al==str(i)): v.manda(msg,1,solto)
    except (asyncio.IncompleteReadError,asyncio.TimeoutError,ConnectionError,ValueError,OSError,AttributeError): pass
    finally:
        if u.n is not None and g.get(u.n) is u:
            del g[u.n]; S.avisa(t='saiu',n=u.n)
            if not g: S.vazia=time.time()
def pagina(corpo,titulo='Quarteirão Zero'):
    return ('<!DOCTYPE html><html lang="pt-BR"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="robots" content="noindex"><title>'+titulo+'</title><style>'
    '*{box-sizing:border-box;margin:0}body{min-height:100vh;display:flex;align-items:center;padding:8vw 6vw;background:#17161f;color:#f3eee4;font:17px/1.5 "Segoe UI",system-ui,sans-serif}main{width:min(460px,100%)}h1{font-size:54px;line-height:1;font-weight:800;letter-spacing:-.02em;margin-bottom:14px}p{color:#d6d0c6;margin-bottom:22px}'
    'button,.b{display:block;width:100%;text-align:center;text-decoration:none;font:700 18px "Segoe UI",system-ui,sans-serif;padding:14px 30px;border:0;border-radius:6px;background:#d8512f;color:#fff;cursor:pointer;margin-bottom:12px}button:hover{background:#ea6542}.b{background:#4a4656}.b:hover{background:#5b5669}:focus-visible{outline:3px solid #fff;outline-offset:3px}'
    'label{display:block;margin-bottom:6px;color:#d6d0c6}input{width:100%;font:17px "Segoe UI",system-ui,sans-serif;padding:12px 14px;margin-bottom:14px;border:1px solid rgba(255,255,255,.22);border-radius:6px;background:rgba(0,0,0,.35);color:#fff}.e{color:#ff9a80}fieldset{border:0;padding:0;margin-bottom:18px}legend{padding:0;margin-bottom:8px;color:#d6d0c6}.q{display:flex;gap:6px}.q label{flex:1;margin:0;cursor:pointer}.q input{position:absolute;opacity:0;width:1px;height:1px;margin:0;padding:0}.q span{display:block;text-align:center;padding:10px 0;border-radius:6px;background:#2b2935;color:#fff;font-weight:700}.q label:hover span{background:#3b3847}.q input:checked+span{background:#f3eee4;color:#17161f}.q input:focus-visible+span{outline:3px solid #fff;outline-offset:3px}</style></head><body><main><h1>Quarteirão Zero</h1>'+corpo+'</main></body></html>').encode()
INICIO='<p>Zumbis no bairro. Crie uma sala e mande o link para os amigos.</p><form method="post" action="/nova"><fieldset><legend>Limite de jogadores, contando você</legend><div class="q">'+''.join(f'<label><input type="radio" name="max" value="{i}"{" checked" if i==min(4,TETO) else ""}><span>{i}</span></label>' for i in range(2,TETO+1))+'</div></fieldset><button>Criar sala</button></form><a class="b" href="/jogar/">Jogar sozinho</a><p>Jogue no computador, com mouse e teclado.</p>'
def pede_senha(erro=''): return pagina('<p>Digite a senha para entrar. Se você recebeu um link de sala, use o link: ele não pede senha.</p>'+(f'<p class="e">{html.escape(erro)}</p>' if erro else '')+'<form method="post" action="/entrar"><label for="s">Senha</label><input id="s" name="senha" type="password" autocomplete="current-password" autofocus required><button>Entrar</button></form>')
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
            sala=re.fullmatch(r'/s/([\w-]{8,40})/(ws)?',url); S=salas.get(sala[1]) if sala else None
            if met=='POST':
                n=int(cab.get('content-length') or 0)
                if n>2000 or not propria: resp('403 Forbidden'); break
                corpo=(await asyncio.wait_for(r.readexactly(n),10)).decode('utf8','replace')
                if url=='/entrar':
                    if not vezes(ip,'senha',8,600): tela(pede_senha('Muitas tentativas. Espere 10 minutos.'),'429 Too Many Requests')
                    elif hmac.compare_digest((parse_qs(corpo).get('senha') or [''])[0].encode(),SENHA.encode()): tenta.pop((ip,'senha'),None); resp('303 See Other',Location='/',Set_Cookie=bis)
                    else: tela(pede_senha('Senha errada.'),'401 Unauthorized')
                elif url=='/nova' and tem:
                    if len(salas)>=MAX_SALAS or not vezes(ip,'sala',12,600): tela(pagina('<p>Há salas demais abertas agora. Tente de novo daqui a alguns minutos.</p><a class="b" href="/">Voltar</a>'),'429 Too Many Requests')
                    else: m=(parse_qs(corpo).get('max') or [''])[0]; S=Sala(max(2,min(TETO,int(m))) if re.fullmatch('[0-9]',m) else min(4,TETO)); salas[S.chave]=S; resp('303 See Other',Location=f'/s/{S.chave}/#dono={S.dono}',Cache_Control='no-store')
                else: resp('303 See Other',Location='/')
            elif met not in('GET','HEAD'): resp('405 Method Not Allowed'); break
            elif url=='/saude': resp('200 OK',b'ok',Content_Type='text/plain')
            elif sala and sala[2]:
                if not S or not propria or cab.get('upgrade','').lower()!='websocket' or 'sec-websocket-key' not in cab: resp('403 Forbidden'); break
                await conversa(r,w,cab,S,f'{proto}://{host}/s/{S.chave}/'); break
            elif sala:                            # quem tem o link da sala entra sem senha
                if S: jogo(Set_Cookie=bis)
                else: tela(pagina('<p>Esta sala já fechou. Peça um link novo para quem te convidou.</p><a class="b" href="/">Ir para o início</a>'),'404 Not Found')
            elif url.startswith('/a/') and url[3:] in arq:
                b,z,t=arq[url[3:]]
                if not tem: resp('403 Forbidden')
                elif z and 'gzip' in cab.get('accept-encoding',''): resp('200 OK',z,Content_Type=t,Content_Encoding='gzip',Cache_Control='private, max-age=31536000, immutable',Vary='Accept-Encoding')
                else: resp('200 OK',b,Content_Type=t,Cache_Control='private, max-age=31536000, immutable')
            elif url=='/': tela(pagina(INICIO) if tem else pede_senha())
            elif url=='/jogar/':
                if tem: jogo()
                else: resp('303 See Other',Location='/')
            else: tela(pagina('<p>Não há nada neste endereço.</p><a class="b" href="/">Ir para o início</a>'),'404 Not Found')
            await asyncio.wait_for(w.drain(),300)
    except Exception: pass
    finally:
        conexoes-=1
        try: w.close()
        except Exception: pass
async def pulso():
    while True:
        await asyncio.sleep(12); a=time.time()
        for k,S in list(salas.items()):
            if S.vazia and a-S.vazia>VAZIA: del salas[k]; continue
            for u in list(S.gente.values()): u.manda(b'',9)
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
