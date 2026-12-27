"""Consentimento OAuth e envio oficial. Nunca retorna tokens ao navegador."""
import json
import os
import re
import secrets
import time
from pathlib import Path
from urllib.parse import urlencode, urlsplit

import httpx
from cryptography.fernet import Fernet, InvalidToken
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import RedirectResponse

from core import db, user

router = APIRouter()
GOOGLE = "https://www.googleapis.com/youtube/v3/"
PIN = "https://api.pinterest.com/v5/"
TT = "https://open.tiktokapis.com/v2/"
SCOPE = {
    "TikTok": "user.info.basic",
    "YouTube": "https://www.googleapis.com/auth/youtube.upload https://www.googleapis.com/auth/youtube.readonly",
    "Facebook": "pages_show_list,pages_read_engagement,pages_manage_posts",
    "Instagram": "pages_show_list,pages_read_engagement,instagram_basic,instagram_content_publish",
    "Pinterest": "user_accounts:read,boards:read,pins:read,pins:write",
}
PREFIX = {"TikTok":"TIKTOK","YouTube":"GOOGLE","Facebook":"META","Instagram":"META","Pinterest":"PINTEREST"}


class SocialError(Exception):
    def __init__(self, message, *, auth=False, retry=None, uncertain=False):
        self.auth_error = auth
        self.safe_retry = retry is not None and not uncertain
        self.retry_after = retry or 60
        self.uncertain = uncertain
        super().__init__(message)


def init():
    with db() as c:
        c.executescript("""
          CREATE TABLE IF NOT EXISTS audience_log(
            seq INTEGER PRIMARY KEY,uid TEXT NOT NULL,pid TEXT NOT NULL,
            observed INTEGER NOT NULL,counts TEXT NOT NULL);
          CREATE INDEX IF NOT EXISTS audience_idx ON audience_log(uid,pid,seq);
          CREATE TABLE IF NOT EXISTS social_state(
            nonce TEXT PRIMARY KEY, uid TEXT, platform TEXT, expires INTEGER);
          CREATE TABLE IF NOT EXISTS social_accounts(
            id TEXT PRIMARY KEY,uid TEXT NOT NULL,platform TEXT NOT NULL,remote TEXT NOT NULL,
            name TEXT NOT NULL,scope TEXT NOT NULL,expires INTEGER,synced INTEGER,
            secret BLOB NOT NULL, UNIQUE(uid,platform,remote));
        """)


def base():
    return os.getenv("ZFLOW_URL","http://127.0.0.1:8000").rstrip("/")


def graph():
    return "https://graph.facebook.com/" + os.getenv("META_VERSION","") + "/"


def configured(p):
    if p not in PREFIX:
        return False
    try:
        Fernet(os.environ["ZFLOW_TOKEN_KEY"])
        origin = urlsplit(base())
        if origin.scheme != "https" and not (origin.scheme == "http" and
                                           origin.hostname in ("127.0.0.1","localhost")):
            return False
        if not origin.hostname or origin.path or origin.query or origin.fragment or origin.username:
            return False
        if p=="TikTok" and origin.scheme!="https":
            return False
        if PREFIX[p] == "META" and not re.fullmatch(r"v\d+\.\d+",os.getenv("META_VERSION","")):
            return False
        return all(os.getenv(PREFIX[p]+key) for key in ("_CLIENT_ID","_CLIENT_SECRET"))
    except (KeyError,ValueError):
        return False


def cipher():
    return Fernet(os.environ["ZFLOW_TOKEN_KEY"])


def callback(p):
    return base()+"/api/social/callback/"+p


def request(method,url,token=None,*,binary=False,**kw):
    headers = kw.pop("headers",{})
    if token:
        headers["Authorization"]="Bearer "+token
    try:
        res = httpx.request(method,url,headers=headers,timeout=90,follow_redirects=False,**kw)
    except httpx.RequestError:
        raise SocialError("Conexão interrompida.",retry=60) from None
    if res.status_code == 429 or res.status_code >= 500:
        delay = res.headers.get("retry-after","")
        raise SocialError("Limite ou indisponibilidade da rede.",
                          retry=max(1,int(delay)) if delay.isdigit() else 60)
    if res.status_code in (401,403):
        raise SocialError("Permissão negada. Reconecte a conta.",auth=True)
    if binary and res.status_code==308:
        return res
    if not res.is_success:
        raise SocialError(f"A rede recusou a solicitação (HTTP {res.status_code}).")
    if binary:
        return res
    try:
        data=res.json()
    except ValueError:
        raise SocialError("Resposta inválida da plataforma.") from None
    if not isinstance(data,dict) or data.get("error"):
        raise SocialError("A plataforma não confirmou a solicitação.")
    return data


def exchange(p,*,code=None,refresh=None):
    prefix = PREFIX[p]
    cid, secret = (os.environ[prefix+s] for s in ("_CLIENT_ID","_CLIENT_SECRET"))
    data = ({"code":code,"redirect_uri":callback(p),"grant_type":"authorization_code"}
            if code else {"refresh_token":refresh,"grant_type":"refresh_token"})
    if p=="TikTok":
        return request("POST",TT+"oauth/token/",data=dict(data,client_key=cid,client_secret=secret))
    if p=="Pinterest":
        data["continuous_refresh"]="true"
        return request("POST",PIN+"oauth/token",auth=(cid,secret),data=data)
    url = ("https://oauth2.googleapis.com/token" if p=="YouTube" else graph()+"oauth/access_token")
    return request("POST",url,data=dict(data,client_id=cid,client_secret=secret))


def grant_check(required,actual):
    if not set(re.split("[, ]+",required)).issubset(re.split("[, ]+",actual)):
        raise SocialError("Permissões incompletas. Refaça a autorização.",auth=True)


def tiktok_profile(access):
    result=request("GET",TT+"user/info/",access,params={"fields":"open_id,display_name"},binary=True).json()
    if result.get("error",{}).get("code")!="ok":
        raise SocialError("TikTok não confirmou o perfil.",auth=True)
    return result["data"]["user"]


def profiles(p,token):
    access = token["access_token"]
    if p=="TikTok":
        user=tiktok_profile(access)
        if not user["open_id"] or user["open_id"]!=token.get("open_id"):
            raise SocialError("TikTok devolveu outra identidade.",auth=True)
        yield user["open_id"],user["display_name"],token
    elif p=="YouTube":
        batch=request("GET",GOOGLE+"channels",access,params={"part":"snippet","mine":"true","maxResults":50})
        rows=batch["items"]
        if len(rows)!=1 or batch.get("nextPageToken"):
            raise SocialError("Autorize um canal específico do YouTube por vez.",auth=True)
        for row in rows:
            yield row["id"],row["snippet"]["title"],token
    elif p=="Pinterest":
        row=request("GET",PIN+"user_account",access)
        yield row["id"],row["username"],token
    else:
        perms=request("GET",graph()+"me/permissions",access)["data"]
        grant_check(SCOPE[p],",".join(i["permission"] for i in perms if i["status"]=="granted"))
        fields="id,name,access_token,tasks"
        if p=="Instagram":
            fields+=",instagram_business_account{id,username}"
        params={"fields":fields,"limit":100}
        while True:
            batch=request("GET",graph()+"me/accounts",access,params=params)
            for row in batch["data"]:
                if not row.get("access_token") or not {"CREATE_CONTENT","MANAGE"}.intersection(row.get("tasks",[])):
                    continue
                profile=row if p=="Facebook" else row.get("instagram_business_account")
                if profile:
                    yield profile["id"],profile.get("username",row["name"]),{"access_token":row["access_token"]}
            paging=batch.get("paging",{})
            if not paging.get("next"):
                break
            params["after"]=paging["cursors"]["after"]


def seal(uid,p,remote,token):
    return cipher().encrypt(json.dumps([uid,p,remote,token]).encode())


def persist(uid,p,token):
    scope=token.get("scope") or SCOPE[p]
    grant_check(SCOPE[p],scope)
    rows=list(profiles(p,token))
    if not rows:
        raise SocialError("Nenhum perfil elegível com permissão de publicação.")
    now=int(time.time())
    expiry=now+int(token["expires_in"]) if token.get("expires_in") else None
    with db() as c:
        for remote,name,credentials in rows:
            remote=str(remote)
            encrypted=seal(uid,p,remote,credentials)
            c.execute("""INSERT INTO social_accounts VALUES(?,?,?,?,?,?,?,?,?)
               ON CONFLICT(uid,platform,remote) DO UPDATE SET
               name=excluded.name, scope=excluded.scope, expires=excluded.expires,
               synced=excluded.synced, secret=excluded.secret""",
               (secrets.token_hex(16),uid,p,remote,name,scope,expiry,now,encrypted))


def list_accounts(uid):
    with db() as c:
        accounts=[dict(row) for row in c.execute(
            "SELECT id,platform,remote,name,scope,expires,synced FROM social_accounts WHERE uid=? ORDER BY platform,name",(uid,))]
    for item in accounts:
        item["active"]=configured(item["platform"]) and (
            item["expires"] is None or item["expires"]>time.time())
    return accounts


def credentials(uid,aid,renew=False):
    with db() as c:
        a=c.execute("SELECT * FROM social_accounts WHERE uid=? AND id=?",(uid,aid)).fetchone()
    if not a or not configured(a["platform"]):
        raise SocialError("Conta ausente ou configuração incompleta.",auth=True)
    try:
        owner,p,remote,token=json.loads(cipher().decrypt(a["secret"]))
    except (ValueError,InvalidToken):
        raise SocialError("Verifique a chave de tokens ou reconecte a conta.",auth=True) from None
    if [owner,p,remote]!=[uid,a["platform"],a["remote"]]:
        raise SocialError("Vínculo inválido.",auth=True)
    grant_check(SCOPE[p],a["scope"])
    if renew or (a["expires"] and a["expires"] < time.time()+120):
        if not token.get("refresh_token"):
            raise SocialError("Renove a autorização no provedor.",auth=True)
        try:
            fresh=exchange(p,refresh=token["refresh_token"])
        except SocialError as exc:
            if exc.safe_retry:
                raise
            raise SocialError("Renovação recusada. Reconecte a conta.",auth=True) from None
        grant_check(SCOPE[p],fresh.get("scope") or a["scope"])
        token.update(fresh)
        expiry=int(time.time())+int(fresh["expires_in"])
        with db() as c:
            if c.execute("UPDATE social_accounts SET secret=?, expires=? WHERE uid=? AND id=? AND secret=?",
                         (seal(uid,p,remote,token),expiry,uid,aid,a["secret"])).rowcount!=1:
                raise SocialError("Conta alterada durante a renovação.",auth=True)
    return p,remote,token["access_token"]


def setup_status(p):
    missing=[PREFIX[p]+suffix for suffix in ("_CLIENT_ID","_CLIENT_SECRET")
             if not os.getenv(PREFIX[p]+suffix)]
    try:
        Fernet(os.environ["ZFLOW_TOKEN_KEY"])
    except (ValueError,KeyError):
        missing.append("ZFLOW_TOKEN_KEY")
    if PREFIX[p]=="META" and not re.fullmatch(r"v\d+\.\d+",os.getenv("META_VERSION","")):
        missing.append("META_VERSION")
    if p=="TikTok" and not base().startswith("https://"):
        missing.append("ZFLOW_URL com HTTPS")
    return {"configured":configured(p),"scope":SCOPE[p],"callback":callback(p),"missing":missing}


@router.get("/api/accounts")
def accounts(request:Request):
    return {"accounts":list_accounts(user(request)), "providers":{
        p:setup_status(p) for p in SCOPE}}


@router.post("/api/social/connect/{p}")
def connect(p:str,request:Request):
    uid=user(request)
    if not configured(p):
        raise HTTPException(400,"Configure as credenciais e a chave de tokens.")
    nonce=secrets.token_urlsafe(32)
    with db() as c:
        c.execute("DELETE FROM social_state WHERE expires<=?",(time.time(),))
        c.execute("INSERT INTO social_state VALUES(?,?,?,?)",(nonce,uid,p,int(time.time())+600))
    params=dict(client_id=os.environ[PREFIX[p]+"_CLIENT_ID"],redirect_uri=callback(p),
                scope=SCOPE[p],state=nonce,response_type="code")
    if p=="TikTok":
        params["client_key"]=params.pop("client_id")
        url="https://www.tiktok.com/v2/auth/authorize/"
    elif p=="YouTube":
        url="https://accounts.google.com/o/oauth2/v2/auth"
        params.update(access_type="offline",prompt="consent select_account")
    elif p=="Pinterest":
        url="https://www.pinterest.com/oauth/"
    else:
        url="https://www.facebook.com/"+os.environ["META_VERSION"]+"/dialog/oauth"
        params["auth_type"]="rerequest"
    return {"url":url+"?"+urlencode(params)}


@router.get("/api/social/callback/{p}")
def finish(p:str,request:Request,state:str="",code:str=""):
    uid=user(request)
    with db() as c:
        used=c.execute("DELETE FROM social_state WHERE nonce=? AND uid=? AND platform=? AND expires>?",
                       (state,uid,p,time.time())).rowcount
    if not used or not configured(p) or not code:
        raise HTTPException(400,"Solicitação expirada, recusada ou já utilizada.")
    try:
        persist(uid,p,exchange(p,code=code))
    except SocialError as e:
        raise HTTPException(400,str(e)) from None
    except (KeyError,TypeError,ValueError):
        raise HTTPException(400,"Dados incompletos. Confira as permissões da conta.") from None
    return RedirectResponse("/#accounts",303,headers={"Referrer-Policy":"no-referrer","Cache-Control":"no-store"})


@router.post("/api/social/disconnect/{aid}")
def disconnect(aid:str,request:Request):
    uid=user(request)
    with db() as c:
        c.execute("DELETE FROM social_accounts WHERE uid=? AND id=?",(uid,aid))
    return {"ok":True}


def check_profile(p,remote,token):
    if p=="TikTok":
        row={"id":tiktok_profile(token)["open_id"]}
    elif p=="Pinterest":
        row=request("GET",PIN+"user_account",token)
    elif p=="YouTube":
        batch=request("GET",GOOGLE+"channels",token,params={"part":"id","mine":"true","maxResults":50})
        row=batch["items"][0] if len(batch["items"])==1 and not batch.get("nextPageToken") else {}
    else:
        row=request("GET",graph()+remote,token,params={"fields":"id"})
    if str(row.get("id"))!=remote:
        raise SocialError("Perfil autorizado divergente.",auth=True)


@router.post("/api/social/check/{aid}")
def check(aid:str,request:Request,renew:bool=False):
    uid=user(request)
    try:
        check_profile(*credentials(uid,aid,renew))
    except SocialError as e:
        raise HTTPException(400,str(e)) from None
    except (KeyError,TypeError,ValueError):
        raise HTTPException(400,"Perfil não confirmado pela rede.") from None
    with db() as c:
        c.execute("UPDATE social_accounts SET synced=? WHERE uid=? AND id=?",(int(time.time()),uid,aid))
    return {"ok":True}


@router.get("/api/social/boards/{aid}")
def boards(aid:str,req:Request):
    try:
        p,remote,token=credentials(user(req),aid)
        if p!="Pinterest":
            raise HTTPException(400,"Selecione uma conta do Pinterest.")
        check_profile(p,remote,token)
        rows=[]
        params={"page_size":100}
        for _ in range(20):
            batch=request("GET",PIN+"boards",token,params=params)
            rows.extend({"id":i["id"],"name":i["name"]} for i in batch["items"])
            if not batch.get("bookmark"):
                break
            params["bookmark"]=batch["bookmark"]
        return {"boards":rows}
    except SocialError as e:
        raise HTTPException(400,str(e)) from None


def secure_url(url,domain=None):
    p=urlsplit(url)
    if (p.scheme!="https" or not p.hostname or p.username or p.password or
            (domain and not (p.hostname==domain or p.hostname.endswith("."+domain)))):
        raise SocialError("Destino HTTPS inválido.")
    return url


def poll(read,ready,failed):
    for i in range(24):
        if i:
            time.sleep(5)
        row=read()
        if ready(row):
            return row
        if failed(row):
            raise SocialError("Processamento recusado pela rede.")
    raise SocialError("Processamento pendente. Confira a rede antes de prosseguir.")


def youtube(token,path,post):
    title=post["title"].strip()
    description=post.get("description","")
    if not title or len(title)>100 or len(description.encode())>5000 or any(c in title+description for c in "<>"):
        raise SocialError("Revise o título e a descrição do YouTube.")
    if post.get("privacy") not in ("public","private","unlisted") or type(post.get("children")) is not bool:
        raise SocialError("Escolha a privacidade e o público infantil.")
    size=path.stat().st_size
    session=request("POST","https://www.googleapis.com/upload/youtube/v3/videos",token,
        params={"uploadType":"resumable","part":"snippet,status","notifySubscribers":"false"},
        headers={"X-Upload-Content-Length":str(size),"X-Upload-Content-Type":"video/mp4"},
        json={"snippet":{"title":title,"description":description},
              "status":{"privacyStatus":post["privacy"],"selfDeclaredMadeForKids":post["children"]}},binary=True)
    url=secure_url(session.headers["Location"],"googleapis.com")
    start=stalls=0
    with path.open("rb") as f:
        while start<size:
            f.seek(start)
            chunk=f.read(8*1024*1024)
            if not chunk:
                raise SocialError("Arquivo alterado durante o envio.")
            try:
                res=request("PUT",url,token,content=chunk,binary=True,headers={
                    "Content-Type":"video/mp4","Content-Range":f"bytes {start}-{start+len(chunk)-1}/{size}"})
            except SocialError as e:
                if not e.safe_retry or e.retry_after>120:
                    raise
                time.sleep(e.retry_after)
                res=request("PUT",url,token,content=b"",binary=True,
                            headers={"Content-Range":f"bytes */{size}"})
            if res.status_code in (200,201):
                vid=res.json()["id"]
                break
            if res.status_code!=308:
                raise SocialError("Resposta de upload inesperada.")
            match=re.fullmatch(r"bytes=0-(\d+)",res.headers.get("range",""))
            offset=int(match[1])+1 if match else 0
            stalls=stalls+1 if offset<=start else 0
            if stalls>2 or offset>start+len(chunk):
                raise SocialError("Upload parcial sem progresso.")
            start=offset
        else:
            raise SocialError("Envio sem confirmação de ID.")
    def status():
        rows=request("GET",GOOGLE+"videos",token,params={"id":vid,"part":"status"})["items"]
        return rows[0]["status"] if rows else {}
    row=poll(status,lambda r:r.get("uploadStatus")=="processed",
             lambda r:r.get("uploadStatus") in ("deleted","failed","rejected"))
    if row.get("privacyStatus")!=post["privacy"]:
        raise SocialError("Vídeo processado com privacidade diferente. Verifique o YouTube Studio.")
    return {"id":vid,"url":"https://www.youtube.com/watch?v="+vid,"privacy":post["privacy"]}


def instagram(remote,token,post):
    if len(post.get("description",""))>2200 or not post.get("media_url"):
        raise SocialError("Informe URL HTTPS acessível à Meta e legenda de até 2.200 caracteres.")
    container=request("POST",graph()+remote+"/media",token,data={
        "media_type":"REELS","video_url":secure_url(post["media_url"]),
        "caption":post.get("description","")})["id"]
    poll(lambda:request("GET",graph()+container,token,params={"fields":"status_code"}),
         lambda r:r.get("status_code")=="FINISHED",lambda r:r.get("status_code") in ("ERROR","EXPIRED"))
    vid=request("POST",graph()+remote+"/media_publish",token,data={"creation_id":container})["id"]
    row=poll(lambda:request("GET",graph()+vid,token,params={"fields":"id,permalink"}),
             lambda r:r.get("id")==vid and r.get("permalink"),lambda r:False)
    return {"id":vid,"url":secure_url(row["permalink"],"instagram.com")}


def facebook(remote,token,path,post):
    url=graph()+remote+"/video_reels"
    job=request("POST",url,token,data={"upload_phase":"start"})
    vid=job["video_id"]
    with path.open("rb") as f:
        upload=request("POST",secure_url(job["upload_url"],"facebook.com"),
            headers={"Authorization":"OAuth "+token,"offset":"0","file_size":str(path.stat().st_size),
                     "Content-Type":"application/octet-stream","Content-Length":str(path.stat().st_size)},content=f)
    if not upload.get("success"):
        raise SocialError("Upload da Página não confirmado.")
    finish=request("POST",url,token,data={"upload_phase":"finish","video_id":vid,
        "video_state":"PUBLISHED","title":post.get("title",""),"description":post.get("description","")})
    if not finish.get("success"):
        raise SocialError("A Página não confirmou o envio.")
    poll(lambda:request("GET",graph()+vid,token,params={"fields":"status"}),
         lambda r:r["status"].get("publishing_phase",{}).get("status")=="complete" and r["status"].get("video_status")=="ready",
         lambda r:r["status"].get("video_status")=="error")
    return {"id":vid,"url":"https://www.facebook.com/reel/"+vid}


def pinterest(token,path,post):
    if not str(post.get("board","")).isdigit() or len(post["title"])>100 or len(post.get("description",""))>800:
        raise SocialError("Confira pasta, título e descrição do Pin.")
    payload={"board_id":str(post["board"]),"title":post["title"],"description":post.get("description","")}
    if post.get("link"):
        payload["link"]=secure_url(post["link"])
    job=request("POST",PIN+"media",token,json={"media_type":"video"})
    mid=job["media_id"]
    with path.open("rb") as f:
        request("POST",secure_url(job["upload_url"]),data=job["upload_parameters"],
                files={"file":("video.mp4",f,"video/mp4")},binary=True)
    poll(lambda:request("GET",PIN+"media/"+mid,token),
         lambda r:r["status"]=="succeeded",lambda r:r["status"]=="failed")
    payload["media_source"]={"source_type":"video_id","media_id":mid,"cover_image_key_frame_time":0}
    vid=request("POST",PIN+"pins",token,json=payload)["id"]
    if request("GET",PIN+"pins/"+vid,token).get("id")!=vid:
        raise SocialError("Pin não confirmado.")
    return {"id":vid,"url":"https://www.pinterest.com/pin/"+vid+"/"}


def publish(uid,account_id,path:Path,post:dict):
    # Só erros de leitura anteriores ao envio são elegíveis a nova tentativa.
    started=False
    try:
        p,remote,token=credentials(uid,account_id)
        if p=="TikTok":
            raise SocialError("TikTok requer confirmação manual.")
        if post.get("platform",p)!=p or post.get("profile_id",remote)!=remote:
            raise SocialError("Rede divergente da conta.")
        check_profile(p,remote,token)
        if not path.is_file() or not path.stat().st_size:
            raise SocialError("Vídeo não encontrado.")
        started=True
        if p=="YouTube":
            return youtube(token,path,post)
        if p=="Facebook":
            return facebook(remote,token,path,post)
        if p=="Instagram":
            return instagram(remote,token,post)
        if p=="Pinterest":
            return pinterest(token,path,post)
        raise SocialError("Use publicação assistida.")
    except SocialError as e:
        if not started:
            raise
        raise SocialError(str(e)+" Verifique a publicação antes de reenviar.",uncertain=True) from None
    except (TypeError,KeyError,ValueError,OSError,IndexError):
        raise SocialError("Dados incompletos ou sem confirmação da rede.",uncertain=started) from None


def measurements(p,token,vid):
    if p=="YouTube":
        rows=request("GET",GOOGLE+"videos",token,params={"id":vid,"part":"statistics"})["items"]
        row=rows[0]["statistics"] if rows else {}
        fields={"viewCount":"Visualizações","likeCount":"Curtidas","commentCount":"Comentários"}
    elif p=="Instagram":
        row=request("GET",graph()+vid,token,params={"fields":"like_count,comments_count"})
        fields={"like_count":"Curtidas","comments_count":"Comentários"}
    elif p=="Facebook":
        data=request("GET",graph()+vid,token,params={"fields":"comments.limit(0).summary(true),likes.limit(0).summary(true)"})
        row={k:v.get("summary",{}).get("total_count") for k,v in data.items() if isinstance(v,dict)}
        fields={"likes":"Curtidas","comments":"Comentários"}
    elif p=="Pinterest":
        data=request("GET",PIN+"pins/"+vid,token,params={"pin_metrics":"true"})
        row=data.get("pin_metrics",{}).get("lifetime_metrics",{})
        fields={"IMPRESSION":"Impressões","SAVE":"Salvamentos","PIN_CLICK":"Cliques no Pin",
                "VIDEO_MRC_VIEW":"Reproduções MRC","OUTBOUND_CLICK":"Cliques externos"}
    else:
        return {}
    return {label:int(row[key]) for key,label in fields.items() if str(row.get(key,"")).isdigit()}


@router.post("/api/social/metrics/{pid}")
def metrics(pid:str,req:Request):
    uid=user(req)
    with db() as c:
        item=c.execute("""SELECT account,platform,remote_id FROM publications
             WHERE uid=? AND id=? AND status='published'""",(uid,pid)).fetchone()
    if not item or not item["account"] or not item["remote_id"]:
        raise HTTPException(404,"Publicação automática não encontrada.")
    try:
        p,_,token=credentials(uid,item["account"])
        if p!=item["platform"] or not re.fullmatch(r"[A-Za-z0-9_-]+",item["remote_id"]):
            raise HTTPException(400,"Verifique o identificador da publicação.")
        counts=measurements(p,token,item["remote_id"])
        observed=int(time.time())
        if counts:
            with db() as c:
                c.execute("INSERT INTO audience_log(uid,pid,observed,counts) VALUES(?,?,?,?)",
                          (uid,pid,observed,json.dumps(counts)))
        return {"metrics":counts,"at":observed}
    except SocialError as e:
        raise HTTPException(400,str(e)) from None
    except (ValueError,KeyError,AttributeError,TypeError):
        raise HTTPException(400,"Métricas indisponíveis para esta conta.") from None

def snapshots(c,uid,account=None):
    """At most one measurement per publication, including legitimate zeroes."""
    sql="""SELECT p.id,p.actual,m.observed,m.counts FROM publications p
           JOIN audience_log m ON m.seq=(
             SELECT max(seq) FROM audience_log WHERE uid=p.uid AND pid=p.id)
           WHERE p.uid=? AND p.status='published' AND p.actual IS NOT NULL"""
    args=[uid]
    if account is not None:
        sql+=" AND p.account=?"
        args.append(account)
    for row in c.execute(sql,args):
        yield dict(pid=row["id"],actual=row["actual"],at=row["observed"],
                   metrics=json.loads(row["counts"]))


@router.get("/api/social/insights")
def latest_metrics(req:Request):
    uid=user(req)
    with db() as c:
        return {"items":list(snapshots(c,uid))}


@router.get("/api/social/insights/{pid}")
def metric_history(pid:str,req:Request,before:int|None=None):
    uid=user(req)
    with db() as c:
        rows=c.execute("""SELECT m.seq,m.observed,m.counts FROM audience_log m
            JOIN publications p ON p.id=m.pid AND p.uid=m.uid
            WHERE m.uid=? AND m.pid=? AND p.status='published' AND (? IS NULL OR m.seq<?)
            ORDER BY m.seq DESC LIMIT 101""",(uid,pid,before,before)).fetchall()
        return {"items":[dict(at=r["observed"],metrics=json.loads(r["counts"])) for r in rows[:100]],
                "before":rows[99]["seq"] if len(rows)>100 else None}
