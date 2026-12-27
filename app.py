import hashlib, json, time, threading, shutil, secrets, os, re, io, subprocess, tempfile, zipfile
from contextlib import asynccontextmanager
from pathlib import Path
from urllib.parse import urlsplit, quote
from fastapi import FastAPI, Request, Response, HTTPException, Depends, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.exceptions import RequestValidationError
from starlette.middleware.trustedhost import TrustedHostMiddleware
from starlette.background import BackgroundTask
from PIL import Image, ImageOps
from core import DATA,URL,db,user,digest,ident,folder,source,options,enqueue,event
import core,schedule,social,media_engine,google_login

STATIC=Path(__file__).resolve().parent/'static'
LIMIT=int(os.getenv('ZFLOW_MAX_MB','2048'))*1048576
locks=[threading.Lock() for _ in range(32)]
work=threading.BoundedSemaphore(2)

@asynccontextmanager
async def lifespan(app):
    core.init()
    google_login.init()
    social.init()
    schedule.init()
    yield

app=FastAPI(title='Z Flow Studio',lifespan=lifespan,docs_url=None,redoc_url=None)
app.add_middleware(TrustedHostMiddleware,allowed_hosts=[urlsplit(URL).hostname,'localhost','127.0.0.1','testserver'])
app.include_router(google_login.router)
app.include_router(schedule.router)
app.include_router(social.router)

@app.middleware('http')
async def safe(request,call_next):
    if request.method not in ('GET','HEAD'):
        if request.headers.get('origin',URL) not in ({URL} if URL.startswith('https:') else {URL,'http://localhost:8000','http://127.0.0.1:8000'}) or request.headers.get('sec-fetch-site')=='cross-site':
            return JSONResponse({'detail':'Origem recusada.'},403)
        if not request.headers.get('content-length','0').isdigit() or int(request.headers.get('content-length',0))>12*1048576:
            return JSONResponse({'detail':'Envie em blocos de até 8 MB.'},413)
    response=await call_next(request)
    response.headers.update({'Cache-Control':'no-store','X-Content-Type-Options':'nosniff','Referrer-Policy':'no-referrer',
        'Content-Security-Policy':"default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; media-src 'self' blob:; object-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'"})
    return response

@app.exception_handler(RequestValidationError)
async def invalid(request,e):
    return JSONResponse({'detail':'Confira os campos enviados.'},422)

@app.exception_handler(ValueError)
async def bad(request,e):
    return JSONResponse({'detail':str(e)[:240]},400)

def check(ok,msg):
    if not ok: raise HTTPException(400,msg)

def pwd(p,s):
    return hashlib.scrypt(p.encode(),salt=s,n=32768,r=8,p=1,maxmem=67108864)

@app.post('/api/auth/{action}')
def auth(action:str,b:dict,response:Response,request:Request):
    token=request.cookies.get('zf','')
    if action=='logout':
        with db() as c: c.execute('delete from sessions where token=?',(digest(token),))
        response.delete_cookie('zf')
        return {}
    email=str(b.get('email','')).lower().strip()
    password=str(b.get('password',''))
    check(re.fullmatch(r'[^@\s]+@[^@\s]+\.[^@\s]+',email) and len(email)<255 and 10<=len(password)<=256,'Use um e-mail válido e senha com 10 a 256 caracteres.')
    recovery=None
    with db() as c:
        c.execute('create table if not exists limits(k text, t real)')
        c.execute('delete from limits where t<?',(time.time()-60,))
        key=digest(email)
        if c.execute('select count(*) from limits where k=?',(key,)).fetchone()[0]>=10:
            raise HTTPException(429,'Aguarde um minuto para tentar de novo.')
        c.execute('insert into limits values(?,?)',(key,time.time()))
    with db() as c:
        c.execute('begin immediate')
        row=c.execute('select * from users where email=?',(email,)).fetchone()
        salt=os.urandom(16)
        if action=='register':
            invite=os.getenv('ZFLOW_INVITE','')
            if invite and not secrets.compare_digest(digest(invite),digest(str(b.get('invite','')))):
                raise HTTPException(403,'Código de convite inválido.')
            check(not row,'E-mail já cadastrado.')
            uid=ident()
            recovery=secrets.token_urlsafe(24)
            c.execute('insert into users(id,email,salt,password,recovery) values(?,?,?,?,?)',(uid,email,salt,pwd(password,salt),digest(recovery)))
        elif action=='recover':
            check(row and secrets.compare_digest(row['recovery'],digest(str(b.get('code','')))),'Código ou e-mail inválido.')
            uid=row['id']
            recovery=secrets.token_urlsafe(24)
            c.execute('update users set salt=?,password=?,recovery=? where id=?',(salt,pwd(password,salt),digest(recovery),uid))
            c.execute('delete from sessions where uid=?',(uid,))
        else:
            check(action=='login' and row and secrets.compare_digest(pwd(password,row['salt']),row['password']),'E-mail ou senha inválidos.')
            uid=row['id']
        token=secrets.token_urlsafe(32)
        c.execute('delete from limits where k=?',(key,))
        c.execute('insert into sessions values(?,?,?)',(digest(token),uid,time.time()+604800))
        event(c,uid,'Sessão iniciada')
    response.set_cookie('zf',token,max_age=604800,httponly=True,samesite='lax',secure=URL.startswith('https:'))
    return {'recovery':recovery}

@app.get('/api/state')
def state(uid=Depends(user)):
    with db() as c:
        def rows(sql): return [dict(r) for r in c.execute(sql,(uid,))]
        u=c.execute('select email,settings,paused from users where id=?',(uid,)).fetchone()
        media=rows('select id,name,created,info,meta from media where uid=? order by created desc')
        for m in media:
            m.update(json.loads(m.pop('info')))
            m.update(json.loads(m.pop('meta')))
        jobs=rows('select j.id,j.status,j.media_id,j.progress,j.priority,j.attempts,j.created,j.started,j.finished,j.error,m.name from jobs j join media m on m.id=j.media_id where j.uid=? order by j.created desc')
        events=rows('select message,created from events where uid=? order by created desc limit 200')
        beat=c.execute('select max(ts) from heartbeat').fetchone()[0] or 0
    used=0
    for f in folder(uid).iterdir():
        if f.name.endswith(('.upload','.part.mp4','.preview.mp4','.zip')): continue
        try:
            if f.is_file(): used+=f.stat().st_size
        except FileNotFoundError: continue
    return dict(media=media,jobs=jobs,email=u[0],settings=json.loads(u[1]),paused=bool(u[2]),events=events,used=used,free=shutil.disk_usage(DATA).free,worker=time.time()-beat<20,accounts=social.list_accounts(uid),posts=schedule.posts(uid),limit=LIMIT)

@app.post('/api/settings')
def settings(b:dict,uid=Depends(user)):
    with db() as c:
        c.execute('begin immediate')
        s=json.loads(c.execute('select settings from users where id=?',(uid,)).fetchone()[0])
        s.update(b)
        check(len(json.dumps(s))<4000000,'Reduza o tamanho dos modelos.')
        c.execute('update users set settings=? where id=?',(json.dumps(s),uid))
    return s

def part(uid,k):
    check(re.fullmatch('[0-9a-f]{64}',k),'Identificação de envio inválida.')
    return folder(uid)/(k+'.upload')

@app.get('/api/upload/{k}')
def offset(k:str,uid=Depends(user)):
    f=part(uid,k)
    return {'offset':f.stat().st_size if f.exists() else 0}

@app.post('/api/upload/{k}')
def chunk(k:str,file:UploadFile,offset:int,total:int,uid=Depends(user)):
    f=part(uid,k)
    check(0<total<=LIMIT,'Tamanho fora do limite.')
    buf=file.file.read(8388609)
    check(0<len(buf)<=8388608 and offset+len(buf)<=total,'Bloco inválido.')
    check(shutil.disk_usage(DATA).free>len(buf)+100000000,'Libere espaço em disco.')
    with locks[int(k[:2],16)%32]:
        if offset!=(f.stat().st_size if f.exists() else 0): raise HTTPException(409,'Retome o envio selecionando o arquivo novamente.')
        with f.open('ab') as fp: fp.write(buf)
    return {'offset':offset+len(buf)}

def meta(b):
    m={k:str(b[k])[:500] for k in ('category','tags','project','author','origin') if k in b}
    for k in ('favorite','archived','authorized'):
        if k in b: m[k]=b[k] is True
    return m

@app.post('/api/finish/{k}')
def finish(k:str,b:dict,uid=Depends(user)):
    f=part(uid,k)
    name=Path(str(b.get('name',''))).name[:200]
    check(Path(name).suffix.lower() in ('.mov','.mp4','.webm','.mkv','.m4v','.avi'),'Formato não aceito.')
    with locks[int(k[:2],16)%32],work:
        check(f.exists() and f.stat().st_size==b.get('size'),'Envio incompleto.')
        with f.open('rb') as fp: h=hashlib.file_digest(fp,'sha256').hexdigest()
        i=ident()
        thumb=folder(uid)/(i+'.jpg')
        with db() as c:
            prior=c.execute('select id from media where uid=? and hash=?',(uid,h)).fetchone()
            if prior:
                f.unlink()
                c.execute("update media set meta=json_set(meta,'$.duplicate',1) where id=?",(prior[0],))
                return {'duplicate':True,'id':prior[0]}
        try:
            info=media_engine.probe(f)
            info['size']=f.stat().st_size
            media_engine.thumbnail(f,thumb)
        except Exception:
            f.unlink(missing_ok=True)
            thumb.unlink(missing_ok=True)
            raise HTTPException(400,'Vídeo corrompido ou codec incompatível.')
        with db() as c:
            c.execute('begin immediate')
            if not c.execute('insert or ignore into media values(?,?,?,?,?,?,?)',(i,uid,name,h,json.dumps(info),json.dumps(meta(b)),time.time())).rowcount:
                thumb.unlink(missing_ok=True)
                f.unlink()
                return {'duplicate':True,'id':c.execute('select id from media where uid=? and hash=?',(uid,h)).fetchone()[0]}
            s=json.loads(c.execute('select settings from users where id=?',(uid,)).fetchone()[0])
            if s.get('autoRender') and b.get('authorized') is True:
                enqueue(c,uid,[i],s.get('editor',{}))
                event(c,uid,'Automação de importação · '+name)
            f.replace(folder(uid)/i)
            event(c,uid,'Importado · '+name)
        return {'id':i}

@app.post('/api/metadata')
def metadata(b:dict,uid=Depends(user)):
    with db() as c:
        c.execute('begin immediate')
        for i in b.get('ids',[]):
            r=c.execute('select meta from media where id=? and uid=?',(i,uid)).fetchone()
            if r:
                c.execute('update media set meta=? where id=?',(json.dumps({**json.loads(r[0]),**meta(b)}),i))
                if meta(b).get('authorized') is False:
                    n=schedule.pause_revoked(c,uid,i)
                    if n: event(c,uid,f'Autorização retirada · {n} publicação(ões) pausada(s)')
    return {}

@app.get('/api/media/{i}/thumb')
def thumb(i:str,uid=Depends(user)):
    return FileResponse(source(uid,i).with_suffix('.jpg'))

@app.get('/api/media/{i}/file')
def file(i:str,download:bool=False,uid=Depends(user)):
    p=source(uid,i)
    with db() as c: row=c.execute('select name from media where id=? and uid=?',(i,uid)).fetchone()
    name=row[0] if row else 'ZFlow-'+i[:8]+'.mp4'
    return FileResponse(p,media_type={'.webm':'video/webm','.mov':'video/quicktime','.mkv':'video/x-matroska','.avi':'video/x-msvideo'}.get(Path(name).suffix.lower(),'video/mp4'),filename=name,content_disposition_type='attachment' if download else 'inline')

@app.post('/api/logo')
def logo(file:UploadFile,uid=Depends(user)):
    i=ident()
    try:
        with Image.open(file.file,formats=['PNG','JPEG','WEBP']) as im:
            check(im.width*im.height<=16000000,'Imagem muito grande.')
            im.thumbnail((1200,1200))
            ImageOps.exif_transpose(im).convert('RGBA').save(folder(uid)/(i+'.png'))
    except Exception: raise HTTPException(400,'Use PNG, JPG ou WebP de até 16 megapixels.')
    return {'logo':i}

@app.get('/api/logo/{i}')
def getlogo(i:str,uid=Depends(user)):
    return FileResponse(options(uid,{'logo':i})['logo_path'])

@app.post('/api/render')
def render(b:dict,uid=Depends(user)):
    with db() as c: return {'jobs':enqueue(c,uid,b.get('ids',[]),b.get('config',{}))}

@app.post('/api/queue')
def queue(b:dict,uid=Depends(user)):
    with db() as c:
        a=b.get('action')
        if a in ('pause','resume'):
            c.execute('update users set paused=? where id=?',(a=='pause',uid))
        else:
            sql={'cancel':"status='canceled' where status in ('queued','running')",'retry':"status='queued',progress=0,error='',finished=null where status in ('failed','canceled')",'priority':"priority=priority+1 where status='queued'"}
            check(a in sql,'Ação inválida.')
            c.execute('update jobs set '+sql[a]+' and uid=? and id=?',(uid,b.get('id')))
        event(c,uid,'Fila · '+{'cancel':'cancelar','retry':'repetir','priority':'priorizar','pause':'pausar','resume':'retomar'}[a])
    return {}

@app.post('/api/preview')
def preview(b:dict,uid=Depends(user)):
    i=ident()
    out=folder(uid)/(i+'.preview.mp4')
    with work:
        cfg=options(uid,b.get('config',{}))
        cfg['_preview']=True
        media_engine.render(source(uid,b.get('id')),out,cfg)
    return {'url':'/api/preview/'+i}

@app.get('/api/preview/{i}')
def preview_file(i:str,uid=Depends(user)):
    check(re.fullmatch('[a-f0-9]{32}',i),'Prévia inválida.')
    p=folder(uid)/(i+'.preview.mp4')
    check(p.exists(),'Gere outra prévia.')
    return FileResponse(p)

@app.post('/api/transcribe')
def transcribe(b:dict,uid=Depends(user)):
    with work:
        return {'srt':media_engine.transcribe(source(uid,b.get('id')),b.get('language','pt'))}

@app.get('/')
def home(): return FileResponse(STATIC/'index.html')
app.mount('/static',StaticFiles(directory=STATIC))

@app.get('/api/access')
def access():
    return {'google':google_login.enabled(),'invite':bool(os.getenv('ZFLOW_INVITE'))}

@app.get('/api/health')
def health():
    with db() as c:
        last=c.execute("SELECT ts FROM heartbeat WHERE name='worker'").fetchone()
    online=bool(last and 0<=time.time()-last[0]<20)
    return {'server':True,'worker':online,'ffmpeg':bool(shutil.which('ffmpeg') and shutil.which('ffprobe'))}

@app.get('/api/session')
def session(request:Request):
    try: user(request)
    except HTTPException: return {'active':False}
    return {'active':True}

@app.post('/api/export')
def export(b:dict,uid=Depends(user)):
    ids=list(dict.fromkeys(b.get('ids',[])))
    check(0<len(ids)<=2000,'Selecione até 2000 vídeos.')
    paths=[source(uid,i) for i in ids]
    check(sum(p.stat().st_size for p in paths)+100000000<shutil.disk_usage(DATA).free,'Espaço insuficiente.')
    token=ident()
    target=folder(uid)/(token+'.zip')
    with zipfile.ZipFile(target,'w') as z, db() as c:
        for n,p in enumerate(paths):
            row=c.execute('select name from media where uid=? and id=?',(uid,p.name)).fetchone()
            name=re.sub(r'[^\w. -]','_',row[0]) if row else 'ZFlow-'+p.name[:8]+'.mp4'
            z.write(p,f'{n+1:04}-{name}')
    return {'url':'/api/export/'+token}

@app.get('/api/export/{token}')
def download(token:str,uid=Depends(user)):
    check(re.fullmatch('[a-f0-9]{32}',token),'Link inválido.')
    p=folder(uid)/(token+'.zip')
    check(p.is_file() and time.time()-p.stat().st_mtime<3600,'Link expirado.')
    return FileResponse(p,filename='ZFlow.zip',background=BackgroundTask(p.unlink,missing_ok=True))

@app.post('/api/draft')
def draft(b:dict,uid=Depends(user)):
    import httpx
    model=os.getenv('ZFLOW_OLLAMA')
    check(model,'Defina ZFLOW_OLLAMA com o nome do modelo já instalado no Ollama local.')
    try:
        data=httpx.post('http://127.0.0.1:11434/api/generate',trust_env=False,timeout=120,json={'model':model,'stream':False,'options':{'num_predict':320,'num_ctx':4096,'temperature':0.3,'repeat_penalty':1.15},'prompt':'Responda em até 120 palavras. Crie em português título, gancho, legenda, capa, roteiro, CTA e hashtags. Use apenas fatos da fonte. Rede, tom e transcrição: '+str(b)[:14000]}).raise_for_status().json()
        return {'text':data['response']}
    except Exception: raise HTTPException(503,'Confira se o Ollama e o modelo estão ativos.')
