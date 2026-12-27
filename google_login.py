"""Autenticação Google independente das permissões de publicação."""
import base64
import hashlib
import os
import re
import secrets
import time
from urllib.parse import urlencode, urlsplit

import httpx
import jwt
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import RedirectResponse

from core import URL, db, digest, event, ident

router = APIRouter(prefix="/api/login/google")
CALLBACK = URL + "/api/login/google/callback"
COOKIE = "zf_oidc"
ISSUERS = ("https://accounts.google.com", "accounts.google.com")


def init():
    with db() as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS google_profiles(
            subject TEXT PRIMARY KEY, uid TEXT NOT NULL UNIQUE REFERENCES users(id));
        CREATE TABLE IF NOT EXISTS google_flows(
            state TEXT PRIMARY KEY, browser TEXT NOT NULL, expires INTEGER NOT NULL);
        """)


def enabled():
    origin = urlsplit(URL)
    return bool(os.getenv("ZFLOW_GOOGLE_LOGIN") == "1"
                and os.getenv("GOOGLE_CLIENT_ID") and os.getenv("GOOGLE_CLIENT_SECRET")
                and origin.hostname and not (origin.username or origin.path or origin.query or origin.fragment)
                and (origin.scheme == "https" or (origin.scheme == "http"
                     and origin.hostname in {"127.0.0.1", "localhost"})))


@router.get("/status")
def status():
    return {"enabled": enabled()}


def guard():
    if not enabled():
        raise HTTPException(403, "Login com Google desativado.")


def nonce(verifier):
    return digest("nonce:" + verifier)


@router.get("/start")
def start(request: Request):
    guard()
    if request.headers.get("sec-fetch-site") == "cross-site":
        raise HTTPException(403, "Inicie o login no próprio estúdio.")
    if request.headers.get("host", "").lower() != urlsplit(URL).netloc.lower():
        raise HTTPException(400, "Abra o estúdio pelo endereço configurado em ZFLOW_URL.")
    state, verifier = secrets.token_urlsafe(32), secrets.token_urlsafe(48)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")
    with db() as c:
        c.execute("DELETE FROM google_flows WHERE expires<=?", (time.time(),))
        c.execute("INSERT INTO google_flows VALUES(?,?,?)", (digest(state), digest(verifier), int(time.time())+600))
    params = dict(client_id=os.environ["GOOGLE_CLIENT_ID"], redirect_uri=CALLBACK,
                  scope="openid email", response_type="code", prompt="select_account",
                  state=state, nonce=nonce(verifier), code_challenge=challenge, code_challenge_method="S256")
    response = RedirectResponse("https://accounts.google.com/o/oauth2/v2/auth?" + urlencode(params), 303)
    response.set_cookie(COOKIE, verifier, max_age=600, httponly=True, samesite="lax",
                        secure=URL.startswith("https:"), path="/api/login/google")
    return response


def identity(code, verifier):
    client_id = os.environ["GOOGLE_CLIENT_ID"]
    with httpx.Client(timeout=12, trust_env=False, follow_redirects=False) as client:
        response = client.post("https://oauth2.googleapis.com/token", data={
            "code":code, "code_verifier":verifier, "client_id":client_id,
            "client_secret":os.environ["GOOGLE_CLIENT_SECRET"],
            "redirect_uri":CALLBACK, "grant_type":"authorization_code"})
        token = response.raise_for_status().json()["id_token"]
        header = jwt.get_unverified_header(token)
        if header["alg"] != "RS256":
            raise ValueError
        keys = client.get("https://www.googleapis.com/oauth2/v3/certs").raise_for_status().json()["keys"]
    key = next((k for k in keys if k.get("kid")==header["kid"] and k.get("use")=="sig"
                and k.get("alg")=="RS256" and k.get("kty")=="RSA"), None)
    if not key:
        raise ValueError
    claims = jwt.decode(token, jwt.PyJWK.from_dict(key).key, algorithms=["RS256"],
                        audience=client_id, issuer=ISSUERS,
                        options={"strict_aud": True, "require":["exp","iat","iss","aud","sub","nonce"]})
    if (claims["nonce"] != nonce(verifier) or claims.get("azp",client_id)!=client_id
            or claims.get("email_verified") is not True
            or not re.fullmatch(r"[!-~]{1,255}", claims["sub"])):
        raise ValueError
    email = claims["email"].strip().lower()
    if len(email)>254 or not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        raise ValueError
    return claims["sub"], email


def session(subject, email, previous):
    token = secrets.token_urlsafe(32)
    with db() as c:
        c.execute("BEGIN IMMEDIATE")
        row = c.execute("SELECT uid FROM google_profiles WHERE subject=?", (subject,)).fetchone()
        if row:
            uid = row["uid"]
            if c.execute("SELECT 1 FROM users WHERE email=? AND id<>?", (email,uid)).fetchone():
                raise HTTPException(409,"Este e-mail já pertence a outra conta.")
            c.execute("UPDATE users SET email=? WHERE id=?", (email,uid))
        else:
            if os.getenv("ZFLOW_INVITE"):
                raise HTTPException(403,"Cadastro privado. Use o formulário com convite.")
            if c.execute("SELECT 1 FROM users WHERE email=?", (email,)).fetchone():
                raise HTTPException(409,"Este e-mail já tem cadastro. Use o método de login original.")
            uid = ident()
            # Valores aleatórios impossibilitam login local e recuperação com código vazio.
            c.execute("INSERT INTO users(id,email,salt,password,recovery) VALUES(?,?,?,?,?)",
                      (uid,email,os.urandom(16),os.urandom(64),secrets.token_hex(32)))
            c.execute("INSERT INTO google_profiles VALUES(?,?)", (subject,uid))
        c.execute("DELETE FROM sessions WHERE token=?", (digest(previous),))
        c.execute("INSERT INTO sessions VALUES(?,?,?)", (digest(token),uid,time.time()+604800))
        event(c,uid,"Sessão iniciada com Google")
    return token


@router.get("/callback")
def callback(request: Request, state: str="", code: str=""):
    guard()
    verifier = request.cookies.get(COOKIE, "")
    with db() as c:
        used = c.execute("DELETE FROM google_flows WHERE state=? AND browser=? AND expires>?",
                         (digest(state), digest(verifier), time.time())).rowcount
    if not used or not code or not verifier:
        raise HTTPException(400,"Login expirado ou recusado. Volte ao estúdio e tente novamente.")
    try:
        subject, email = identity(code, verifier)
    except (jwt.PyJWTError, httpx.HTTPError, ValueError, KeyError, TypeError, AttributeError):
        raise HTTPException(401,"Não foi possível confirmar sua identidade com Google.") from None
    token = session(subject, email, request.cookies.get("zf", ""))
    response = RedirectResponse("/", 303)
    response.delete_cookie(COOKIE, path="/api/login/google")
    response.set_cookie("zf",token,max_age=604800,httponly=True,samesite="lax",secure=URL.startswith("https:"))
    return response
