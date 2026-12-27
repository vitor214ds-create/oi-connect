"""Local publication ledger. Store UTC seconds, convert wall times only at edges.

Call init() once, then tick() from a dedicated worker. A timeout after handing
media to a provider requires reconciliation, never an automatic second upload.
"""
import hashlib
from statistics import median
import json
import time
from datetime import date, datetime, time as clock, timedelta, timezone
from urllib.parse import urlsplit
from uuid import uuid4
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field
from typing import Literal

from core import db, source, user, event
import social

router = APIRouter(prefix="/api/posts")
TZ = "America/Sao_Paulo"
NETWORKS = {"Instagram","Facebook","Pinterest","YouTube","TikTok"}
EDITABLE = {"scheduled","paused","manual","failed"}
DOMAINS = {"Instagram":["instagram.com"],"Facebook":["facebook.com","fb.watch"],
           "Pinterest":["pinterest.com","pin.it","pinterest.com.br"],
           "YouTube":["youtube.com","youtu.be"],"TikTok":["tiktok.com"]}


def init():
    with db() as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS publications(
          id TEXT PRIMARY KEY, uid TEXT NOT NULL, media_id TEXT NOT NULL,
          platform TEXT NOT NULL, account TEXT NOT NULL, destination TEXT NOT NULL,
          due INTEGER NOT NULL, status TEXT NOT NULL, attempts INTEGER DEFAULT 0,
          info TEXT NOT NULL, actual INTEGER, started INTEGER, retry INTEGER DEFAULT 0,
          remote_id TEXT, url TEXT, reason TEXT DEFAULT '', batch TEXT NOT NULL);
        CREATE UNIQUE INDEX IF NOT EXISTS occupied ON publications(uid,destination,due)
          WHERE status != 'canceled';
        CREATE INDEX IF NOT EXISTS due_queue ON publications(status,due);
        CREATE TABLE IF NOT EXISTS pub_log(
          post_id TEXT NOT NULL, at INTEGER NOT NULL, status TEXT NOT NULL,
          detail TEXT NOT NULL);
        CREATE INDEX IF NOT EXISTS pub_history ON pub_log(post_id);
        CREATE TABLE IF NOT EXISTS pub_batches(
          uid TEXT NOT NULL, signature TEXT NOT NULL, PRIMARY KEY(uid,signature));
        """)


def now():
    return int(time.time())


def iso(stamp):
    return datetime.fromtimestamp(stamp,timezone.utc).isoformat() if stamp is not None else None


def local_stamp(day, hour, zone):
    try:
        naive = datetime.combine(day, clock.fromisoformat(hour))
        zoned = naive.replace(tzinfo=ZoneInfo(zone))
        if (naive.tzinfo or len(hour)!=5 or zoned.utcoffset()!=zoned.replace(fold=1).utcoffset()
                or datetime.fromtimestamp(zoned.timestamp(),zoned.tzinfo)!=zoned):
            raise ValueError
        return int(zoned.timestamp())
    except (ValueError,ZoneInfoNotFoundError):
        raise HTTPException(422,"Horário inválido ou ambíguo para esse fuso.")


def check(ok, message):
    if not ok:
        raise HTTPException(409,message)


def posts(uid):
    with db() as c:
        return [{**dict(p),**json.loads(p["info"]),"due":iso(p["due"]),"actual":iso(p["actual"])}
                for p in c.execute("""SELECT id,media_id,platform,account,destination,due,status,
                    attempts,actual,remote_id,url,reason,info,batch FROM publications
                    WHERE uid=? ORDER BY due""",(uid,))]


def log(c,pid,status,detail=""):
    c.execute("INSERT INTO pub_log VALUES (?,?,?,?)",(pid,now(),status,detail))


def change(c,p,status,detail="",**fields):
    values = {"status":status,"reason":detail,**fields}
    sql = ", ".join(k+"=?" for k in values)
    c.execute(f"UPDATE publications SET {sql} WHERE id=?",(*values.values(),p["id"]))
    log(c,p["id"],status,detail)
    if status in {"manual","manual_done","published","failed","uncertain","paused"}:
        owner=c.execute("SELECT uid,platform FROM publications WHERE id=?",(p["id"],)).fetchone()
        event(c,owner[0],owner[1]+" · "+(detail or {"published":"Publicação confirmada","paused":"Agendamento pausado"}.get(status,"Atualização de publicação")))


class Target(BaseModel):
    platform: str
    account: str = Field("",max_length=100)
    board: str = Field("",max_length=100)
    times: list[str] = Field(min_length=1,max_length=96)


class Plan(BaseModel):
    ids: list[str] = Field(min_length=1,max_length=2000)
    targets: list[Target] = Field(min_length=1,max_length=250)
    start: date
    end: date
    tz: str = TZ
    title: str = Field("",max_length=255)
    names: dict[str,str] = Field(default_factory=dict,max_length=2000)
    description: str = Field("",max_length=5000)
    tags: str = Field("",max_length=500)
    brand: str = Field("",max_length=100)
    privacy: Literal["private","public","unlisted"]="private"
    children: bool|None=None
    board: str = Field("",max_length=100)
    link: str = Field("",max_length=2048)
    media_url: str = Field("",max_length=2048)
    late: Literal["hold","cancel","next","send"]="hold"
    grace: int = Field(60,ge=1,le=10080)
    mode: Literal["sequence","balanced","fill","history"]="sequence"
    consent: bool=False
    signature: str=""


def eligible(network,info,size):
    desc = info['description']
    if network=="TikTok":
        check(False,"TikTok requer publicação assistida.")
    if network=="YouTube":
        check(not any(ch in info['title']+desc for ch in '<>'),
              'Retire os sinais < e > do título e da descrição do YouTube.')
        check(info["children"] is not None and len(desc.encode())<=5000,
              "Informe o público do YouTube e limite a descrição a 5.000 bytes.")
    if network=="Instagram":
        check(size==1 and info["media_url"].startswith("https://") and len(desc)<=2200,
              "Instagram automático requer um vídeo, URL HTTPS desse vídeo e até 2.200 caracteres.")
    if network=="Pinterest":
        check(info["board"].isdigit() and len(desc)<=800 and
              (not info["link"] or info["link"].startswith("https://")),
              "Confira a pasta do Pinterest, o link HTTPS e o limite de 800 caracteres.")
    if network in ("Pinterest","YouTube"):
        check(len(info["title"])<=100,"Limite o título a 100 caracteres.")


def historical_slots(c,uid,account,platform,tz,slots,count):
    """Rank only comparable slots within each account. Never substitute a cross-network score."""
    key={"YouTube":"Visualizações","Facebook":"Curtidas","Instagram":"Curtidas",
         "Pinterest":"Impressões"}.get(platform)
    zone=ZoneInfo(tz)
    def hour(stamp):
        return datetime.fromtimestamp(stamp,zone).hour
    fallback=sorted(slots[i*len(slots)//count] for i in range(count)) if len(slots)>count else slots
    if not account or not key:
        return fallback,"Distribuição equilibrada. O destino assistido não fornece histórico pela API."
    samples={}
    for row in social.snapshots(c,uid,account):
        if key in row["metrics"] and row["actual"]<=row["at"] and row["actual"]>=now()-180*86400:
            samples.setdefault(hour(row["actual"]),[]).append(row["metrics"][key])
    eligible={hour(stamp) for stamp in slots}
    scores={h:median(values) for h,values in samples.items() if h in eligible and len(values)>=3}
    if len(scores)<2 or len(set(scores.values()))<2:
        return fallback,("Distribuição equilibrada. São necessárias duas horas disponíveis com medianas "
                         "diferentes e ao menos três publicações medidas por hora nos últimos 180 dias.")
    order=sorted(slots,key=lambda stamp:(-scores.get(hour(stamp),-1),stamp))
    detail=" · ".join(f"{h:02}h ({len(samples[h])} posts) = {scores[h]:g}" for h in sorted(scores))
    return sorted(order[:count]),"Mediana por hora de confirmação · "+key+" · "+detail


def build(c,uid,q,accounts,notes=None):
    days = (q.end-q.start).days+1
    check(1<=days<=366,"Selecione um período entre 1 e 366 dias.")
    check(len(q.ids)==len(set(q.ids)),"Há vídeos repetidos.")
    check(len(q.ids)*len(q.targets)<=10000,"Divida a operação em lotes de até 10 mil publicações.")
    rows,conflicts,missing=[],0,0
    destinations=set()
    pins=sum(t.platform=="Pinterest" and bool(t.account) for t in q.targets)
    current=now()
    for target in q.targets:
        network=target.platform
        dest=target.account or "manual:"+network
        check(network in NETWORKS and dest not in destinations,"Destino inválido ou repetido.")
        destinations.add(dest)
        if target.account:
            account=accounts.get(target.account)
            check(account and account["platform"]==network and account.get("active",False),
                  "Conta indisponível. Reconecte ou use publicação assistida.")
        busy={p[0] for p in c.execute("SELECT due FROM publications WHERE uid=? AND destination=? AND status!='canceled'",(uid,dest))}
        slots=[]
        times=sorted(set(target.times))
        check(len(times)==len(target.times),"Há horários repetidos.")
        for n in range(days):
            for t in times:
                stamp=local_stamp(q.start+timedelta(days=n),t,q.tz)
                if q.mode=="fill" and len(slots)>=10000:
                    raise HTTPException(422,"Limite de 10 mil horários por lote.")
                if stamp<=current:
                    continue
                if stamp in busy:
                    conflicts+=1
                    continue
                slots.append(stamp)
                if q.mode not in ("balanced","history","fill") and len(slots)>=len(q.ids):
                    break
            if q.mode not in ("balanced","history","fill") and len(slots)>=len(q.ids):
                break
        if q.mode=="history":
            slots,note=historical_slots(c,uid,target.account,network,q.tz,slots,len(q.ids))
            if notes is not None:
                notes.append(network+" · "+accounts.get(target.account,{}).get("name","Assistida")+" · "+note)
        if q.mode=="balanced" and len(slots)>len(q.ids):
            slots=[slots[i*len(slots)//len(q.ids)] for i in range(len(q.ids))]
        if q.mode=="fill":
            check(len(rows)+len(slots)<=10000,"Reduza a quantidade de horários.")
            missing+=max(0,len(q.ids)-len(slots))
        else:
            missing+=max(0,len(q.ids)-len(slots))
        for i,stamp in enumerate(slots):
            mid=q.ids[i%len(q.ids)]
            info={k:getattr(q,k) for k in ("brand","privacy","children","board","link","media_url","late","grace","tags","tz")}
            info.update(title=q.title.strip() or q.names.get(mid,"")[:100] or "Vídeo",
                        description=(q.description.strip()+"\n"+q.tags.strip()).strip())
            if target.account:
                if account.get("remote"):
                    info.update(profile_id=account["remote"],profile_name=account["name"])
                if network=="Pinterest":
                    info["board"]=target.board or (q.board if pins==1 else "")
                if network!="TikTok":
                    eligible(network,info,len(q.ids))
            rows.append(dict(media_id=mid,platform=network,account=target.account,
                             destination=dest,due=iso(stamp),**info))
    return rows,conflicts,missing


def authorized(c, uid, mid):
    row=c.execute("""SELECT meta FROM media WHERE uid=? AND id=?
        UNION ALL SELECT m.meta FROM jobs j JOIN media m ON m.id=j.media_id
        WHERE j.id=? AND j.uid=? AND m.uid=? AND j.status='ready'""",
        (uid,mid,mid,uid,uid)).fetchone()
    return bool(row and json.loads(row[0] or '{}').get('authorized') is True)


def pause_revoked(c, uid, mid):
    pending=c.execute("""SELECT id FROM publications WHERE uid=? AND status IN ('scheduled','manual')
        AND (media_id=? OR media_id IN (SELECT id FROM jobs WHERE uid=? AND media_id=?))""",
        (uid,mid,uid,mid)).fetchall()
    for row in pending:
        change(c,row,'paused','Autorização de uso retirada na biblioteca.')
    return len(pending)


def create(uid,q,commit):
    accounts={a["id"]:a for a in social.list_accounts(uid)} if any(t.account for t in q.targets) else {}
    for mid in q.ids:
        check(source(uid,mid).is_file(),"Vídeo indisponível.")
    with db() as c:
        if commit:
            c.execute("BEGIN IMMEDIATE")
            check(q.signature and q.consent,"Revise e aprove o plano antes de agendar.")
            check(not c.execute("SELECT 1 FROM pub_batches WHERE uid=? AND signature=?",(uid,q.signature)).fetchone(),
                  "Esse lote já foi agendado.")
        for mid in q.ids:
            check(authorized(c,uid,mid),'Confirme o uso autorizado do original em Biblioteca antes de agendar.')
        notes=[]
        rows,conflicts,missing=build(c,uid,q,accounts,notes)
        signature=hashlib.sha256(json.dumps([uid,rows],sort_keys=True).encode()).hexdigest()
        if not commit:
            return {"rows":[{k:r[k] for k in ("media_id","title","platform","account","due","board")} for r in rows],
                    "signature":signature,"conflicts":conflicts,"missing":missing,"notes":notes}
        check(not missing,"Faltam horários para alguns vídeos. Estenda o período ou reduza a seleção.")
        check(rows and signature==q.signature,"Os horários mudaram. Atualize a prévia.")
        c.execute("INSERT INTO pub_batches VALUES (?,?)",(uid,signature))
        for row in rows:
            pid=uuid4().hex
            due=int(datetime.fromisoformat(row.pop("due")).timestamp())
            values=[row.pop(k) for k in ("media_id","platform","account","destination")]
            c.execute("""INSERT INTO publications(id,uid,media_id,platform,account,destination,due,status,info,batch)
                         VALUES(?,?,?,?,?,?,?,'scheduled',?,?)""",(pid,uid,*values,due,json.dumps(row),signature))
            log(c,pid,"scheduled",iso(due))
        return {"count":len(rows)}


@router.post("/preview")
def preview(req: Request, q: Plan):
    return create(user(req),q,False)


@router.post("/commit")
def commit(req: Request, q: Plan):
    return create(user(req),q,True)


@router.get("/{pid}/history")
def history(req: Request,pid: str):
    uid=user(req)
    with db() as c:
        return [{"at":iso(r[0]),"status":r[1],"detail":r[2]} for r in c.execute("""
          SELECT l.at,l.status,l.detail FROM pub_log l JOIN publications p ON p.id=l.post_id
          WHERE p.uid=? AND p.id=? ORDER BY l.rowid""",(uid,pid))]


class Edit(BaseModel):
    ids: list[str] = Field(min_length=1,max_length=10000)
    action: Literal["pause","resume","move","cancel","confirm","assist","shift","duplicate","reconcile"]
    local: datetime|None=None
    tz: str=TZ
    days: int = Field(0,ge=-366,le=366)
    url: str = Field("",max_length=2048)


def edit(uid,q):
    with db() as c:
        c.execute("BEGIN IMMEDIATE")
        items=[c.execute("SELECT * FROM publications WHERE uid=? AND id=?",(uid,i)).fetchone() for i in set(q.ids)]
        check(all(items),"Publicação indisponível.")
        if q.action=="shift":
            items.sort(key=lambda p:p["due"],reverse=q.days>0)
        for p in items:
            status=p["status"]
            if q.action not in ('pause','cancel','confirm','reconcile'):
                check(authorized(c,uid,p['media_id']),'Revise a autorização na biblioteca antes de reativar.')
            if q.action in ("confirm","reconcile"):
                check(len(items)==1 and status==("manual" if q.action=="confirm" else "uncertain"),
                      "Confirmação indisponível.")
                try:
                    url=urlsplit(q.url)
                    host=url.hostname or ""
                    check(url.scheme=="https" and not url.username and url.path.strip("/") and
                          any(host==d or host.endswith("."+d) for d in DOMAINS[p["platform"]]),
                          "Cole o link HTTPS da publicação nessa rede.")
                except ValueError:
                    raise HTTPException(422,"Link inválido.")
                change(c,p,"manual_done","Link registrado pelo usuário",url=q.url,actual=now())
                continue
            check(status in EDITABLE or (q.action=="duplicate" and status in {"published","manual_done"}),
                  "Não é possível alterar a publicação neste estado.")
            if q.action=="cancel":
                change(c,p,"canceled")
            elif q.action=="pause":
                change(c,p,"paused")
            elif q.action=="resume":
                check(status in {"failed","paused"} and p["due"]>now(),"Escolha um novo horário futuro.")
                change(c,p,"scheduled",retry=0)
            elif q.action=="assist":
                change(c,p,"manual","Envio automático interrompido",retry=0,account="")
            else:
                if q.action=="shift":
                    try:
                        local=datetime.fromtimestamp(p["due"],ZoneInfo(q.tz))+timedelta(days=q.days)
                    except (ValueError,ZoneInfoNotFoundError):
                        raise HTTPException(422,"Fuso inválido.")
                else:
                    check(q.local and len(items)==1,"Escolha um horário.")
                    local=q.local
                stamp=local_stamp(local.date(),local.strftime("%H:%M"),q.tz)
                check(stamp>now(),"Escolha um horário futuro.")
                check(not c.execute("SELECT 1 FROM publications WHERE uid=? AND destination=? AND due=? AND status!='canceled'",
                                    (uid,p["destination"],stamp)).fetchone(),"Horário ocupado.")
                if q.action=="duplicate":
                    new=uuid4().hex
                    c.execute("""INSERT INTO publications(id,uid,media_id,platform,account,destination,due,status,info,batch)
                          SELECT ?,uid,media_id,platform,account,destination,?,'scheduled',info,? FROM publications WHERE id=?""",
                          (new,stamp,new,p["id"]))
                    log(c,new,"scheduled","Cópia · "+iso(stamp))
                else:
                    change(c,p,"scheduled",iso(stamp),due=stamp,retry=0)
        return {"count":len(items)}


@router.post("/edit")
def update(req: Request,q: Edit):
    return edit(user(req),q)


def tick():
    current=now()
    with db() as c:
        c.execute("BEGIN IMMEDIATE")
        for p in c.execute("SELECT id FROM publications WHERE status='sending' AND started<?",(current-3600,)).fetchall():
            change(c,p,"uncertain","Envio interrompido. Verifique na plataforma antes de agir.")
        pending=c.execute("""SELECT * FROM publications WHERE status='scheduled' AND due<=? AND retry<=?
                            ORDER BY due LIMIT 100""",(current,current)).fetchall()
        for p in pending:
            if not authorized(c,p['uid'],p['media_id']):
                change(c,p,'paused','Confira a autorização na biblioteca.')
                continue
            info=json.loads(p["info"])
            if current-p["due"]>info["grace"]*60 and info["late"]!="send":
                if info["late"]=="next":
                    stamp=(current//900+1)*900
                    while c.execute("SELECT 1 FROM publications WHERE uid=? AND destination=? AND due=? AND status!='canceled'",
                                    (p["uid"],p["destination"],stamp)).fetchone():
                        stamp+=900
                    change(c,p,"scheduled","Novo horário · "+iso(stamp),due=stamp,retry=0)
                else:
                    change(c,p,"paused" if info["late"]=="hold" else "canceled","Prazo excedido")
                continue
            if p["platform"]=="TikTok" and p["account"]:
                if not c.execute("SELECT 1 FROM social_accounts WHERE uid=? AND id=? AND platform=? AND remote=?",
                                 (p["uid"],p["account"],p["platform"],info.get("profile_id"))).fetchone():
                    change(c,p,"paused","Perfil do TikTok removido. Confira o destino.")
                else:
                    change(c,p,"manual","Confira no TikTok o perfil "+info["profile_name"]+" · "+info["profile_id"])
                continue
            if not p["account"]:
                change(c,p,"manual","Envio assistido disponível")
                continue
            change(c,p,"sending",attempts=p["attempts"]+1,started=current)
            break
        else:
            return
    try:
        path=source(p["uid"],p["media_id"])
    except Exception:
        with db() as c:
            change(c,p,"failed","Arquivo de origem indisponível")
        return
    try:
        result=social.publish(p["uid"],p["account"],path,{**info,"platform":p["platform"]})
        if not result or not result.get("id"):
            raise ValueError
    except Exception as exc:
        with db() as c:
            c.execute("BEGIN IMMEDIATE")
            if getattr(exc,"auth_error",False):
                for item in c.execute("""SELECT id FROM publications WHERE uid=? AND account=?
                            AND (status='scheduled' OR id=?)""",(p["uid"],p["account"],p["id"])).fetchall():
                    change(c,item,"paused","Reconecte a conta e revise o horário.")
            elif getattr(exc,"safe_retry",False) and p["attempts"]<4:
                retry=now()+max(60*2**p["attempts"],int(getattr(exc,"retry_after",0) or 0))
                change(c,p,"scheduled","Nova tentativa segura · "+iso(retry),retry=retry)
                c.execute("""UPDATE publications SET retry=max(retry,?)
                        WHERE uid=? AND account=? AND status='scheduled'""",(retry,p["uid"],p["account"]))
            elif getattr(exc,"uncertain",True) and not getattr(exc,"safe_retry",False):
                change(c,p,"uncertain","Resposta incerta. Confira a rede. Não haverá reenvio automático.")
            else:
                change(c,p,"failed",str(exc)[:250] or "Envio recusado")
        return
    with db() as c:
        change(c,p,"published",remote_id=str(result["id"]),url=result.get("url"),actual=now())
