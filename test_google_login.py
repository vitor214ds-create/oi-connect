"""Fluxos OIDC com assinaturas locais, sem chamadas externas."""
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import time
import unittest
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

import jwt
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi import FastAPI
from fastapi.testclient import TestClient

import core
import google_login as g


class LoginTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.key=rsa.generate_private_key(public_exponent=65537,key_size=2048)

    def setUp(self):
        self.enterContext(patch.object(core,"DATA",Path(self.enterContext(TemporaryDirectory()))))
        self.enterContext(patch.dict(os.environ,GOOGLE_CLIENT_ID="client",GOOGLE_CLIENT_SECRET="mock",
                                     ZFLOW_GOOGLE_LOGIN="1",ZFLOW_INVITE=""))
        core.init()
        g.init()
        app=FastAPI()
        app.include_router(g.router)
        self.client=self.enterContext(TestClient(app,base_url=g.URL,follow_redirects=False))
        self.mock=self.enterContext(patch("google_login.httpx.Client")).return_value.__enter__.return_value
        key=jwt.algorithms.RSAAlgorithm.to_jwk(self.key.public_key(),as_dict=True)
        self.mock.get.return_value.raise_for_status.return_value.json.return_value={
            "keys":[dict(key,kid="sample",alg="RS256",use="sig")]}

    def flow(self,**kwargs):
        start=self.client.get("/api/login/google/start")
        self.assertEqual(start.status_code,303)
        q=parse_qs(urlsplit(start.headers["location"]).query)
        now=int(time.time())
        claims=dict(sub="id-A",nonce=q["nonce"][0],iss=g.ISSUERS[0],aud="client",iat=now,
                    exp=now+60,email="a@example.org",email_verified=True)
        claims.update(kwargs)
        token=jwt.encode(claims,self.key,algorithm="RS256",headers={"kid":"sample"})
        self.mock.post.return_value.raise_for_status.return_value.json.return_value={"id_token":token}
        return "/api/login/google/callback?code=mock&state="+q["state"][0]

    def test_disabled(self):
        os.environ["ZFLOW_GOOGLE_LOGIN"]="0"
        self.assertFalse(self.client.get("/api/login/google/status").json()["enabled"])
        self.assertEqual(self.client.get("/api/login/google/start").status_code,403)

    def test_binding_and_replay(self):
        path=self.flow()
        original=self.client.cookies.get(g.COOKIE)
        self.client.cookies.clear()
        self.assertEqual(self.client.get(path).status_code,400)
        self.client.cookies.set(g.COOKIE,original)
        self.assertEqual(self.client.get(path).status_code,303)
        self.assertEqual(self.client.get(path).status_code,400)
        self.mock.post.assert_called_once()

    def test_claims(self):
        for change in (dict(nonce="wrong"),dict(iss="wrong"),dict(aud="wrong"),dict(email_verified=False),dict(exp=1)):
            self.assertEqual(self.client.get(self.flow(**change)).status_code,401)
        with core.db() as c:
            self.assertEqual(c.execute("SELECT count(*) FROM users").fetchone()[0],0)

    def test_account_isolation(self):
        with core.db() as c:
            c.execute("INSERT INTO users(id,email) VALUES('local','a@example.org')")
        self.assertEqual(self.client.get(self.flow()).status_code,409)
        self.assertEqual(self.client.get(self.flow(email="other@example.org")).status_code,303)
        self.assertEqual(self.client.get(self.flow(sub="id-B",email="other@example.org")).status_code,409)
        with core.db() as c:
            self.assertNotEqual(c.execute("SELECT uid FROM sessions").fetchone()[0],"local")

    def test_invite(self):
        self.assertEqual(self.client.get(self.flow()).status_code,303)
        os.environ["ZFLOW_INVITE"]="required"
        self.assertEqual(self.client.get(self.flow()).status_code,303)
        self.assertEqual(self.client.get(self.flow(sub="id-B",email="b@example.org")).status_code,403)
        with core.db() as c:
            self.assertEqual(c.execute("SELECT count(*) FROM sessions").fetchone()[0],1)
