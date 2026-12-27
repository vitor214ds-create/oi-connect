import os, sqlite3, time, hashlib, json, secrets, re
from pathlib import Path
from contextlib import contextmanager
from fastapi import HTTPException, Request

DATA = Path(os.getenv('ZFLOW_DATA', Path(__file__).resolve().parent/'data')).resolve()
DATA.mkdir(mode=0o700, parents=True, exist_ok=True)
URL = os.getenv("ZFLOW_URL","http://127.0.0.1:8000").rstrip('/')

@contextmanager
def db():
    con=sqlite3.connect(DATA/'studio.db',timeout=15)
    con.row_factory=sqlite3.Row
    con.execute('PRAGMA foreign_keys=ON')
    try:
        with con:
            yield con
    finally:
        con.close()

def init():
    with db() as c:
        c.execute('pragma journal_mode=WAL')
        c.executescript("""
        create table if not exists users(id text primary key,email text unique,salt blob,password blob,recovery text,settings text default '{}',paused integer default 0);
        create table if not exists sessions(token text primary key,uid text references users(id),expires real);
        create table if not exists media(id text primary key,uid text references users(id),name text,hash text,info text,meta text,created real,unique(uid,hash));
        create table if not exists jobs(id text primary key,uid text references users(id),media_id text references media(id),config text,status text,progress real default 0,attempts integer default 0,priority integer default 0,error text default '',created real,started real,finished real,unique(uid,media_id,config));
        create index if not exists queue on jobs(status,priority,created);
        create table if not exists events(uid text,message text,created real);
        create index if not exists event_user on events(uid,created);
        create table if not exists heartbeat(name text primary key,ts real);
        pragma user_version=1;
        """)

def digest(t):
    return hashlib.sha256(t.encode()).hexdigest()

def user(request:Request):
    with db() as c:
        row=c.execute('select uid from sessions where token=? and expires>?',(digest(request.cookies.get('zf','')),time.time())).fetchone()
    if not row:
        raise HTTPException(401,'Entre para continuar.')
    return row[0]

def event(c,uid,msg):
    c.execute('insert into events values(?,?,?)',(uid,msg,time.time()))

def ident():
    return secrets.token_hex(16)

def folder(uid):
    if not re.fullmatch('[a-f0-9]{32}',uid):
        raise HTTPException(404,'Usuário inválido.')
    p=DATA/uid
    p.mkdir(mode=0o700,exist_ok=True)
    return p

def source(uid,id):
    with db() as c:
        r=c.execute("select id from media where uid=? and id=? union all select id from jobs where uid=? and id=? and status='ready'",(uid,id,uid,id)).fetchone()
    if r:
        path=folder(uid)/r[0]
        if path.is_file():
            return path
    raise HTTPException(404,'Arquivo não encontrado ou indisponível.')

def options(uid,config):
    cfg={k:v for k,v in config.items() if not k.startswith('_') and not k.endswith('_path')}
    logo=cfg.get('logo')
    if logo:
        if not re.fullmatch('[a-f0-9]{32}',str(logo)):
            raise ValueError('Logo inválida.')
        p=folder(uid)/(logo+'.png')
        if not p.exists():
            raise ValueError('Selecione a logo novamente.')
        cfg['logo_path']=p
    if cfg.get('background'):
        cfg['background_path']=options(uid,{'logo':cfg['background']})['logo_path']
    return cfg

def enqueue(c,uid,ids,config):
    options(uid,config)
    cfg=json.dumps(config,sort_keys=True,allow_nan=False)
    if not ids or len(ids)>1500 or len(cfg)>500000:
        raise ValueError('Revise o tamanho do lote ou do modelo.')
    result=[]
    for i in dict.fromkeys(ids):
        if not c.execute('select 1 from media where id=? and uid=?',(i,uid)).fetchone():
            raise ValueError('Selecione um vídeo original disponível.')
        c.execute("insert or ignore into jobs(id,uid,media_id,config,status,created) values(?,?,?,?,'queued',?)",(ident(),uid,i,cfg,time.time()))
        job=c.execute("select id,status from jobs where uid=? and media_id=? and config=?",(uid,i,cfg)).fetchone()
        if job['status'] in ('failed','canceled') or (job['status']=='ready' and not (folder(uid)/job['id']).exists()):
            c.execute("update jobs set status='queued',error='',progress=0,finished=null where id=?",(job['id'],))
        result.append(job['id'])
    event(c,uid,f'Lote solicitado · {len(result)} vídeo(s)')
    return result
