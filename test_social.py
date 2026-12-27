"""Somente transportes simulados. Nenhum teste envia mídia ou usa credenciais reais."""
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

import httpx
from cryptography.fernet import Fernet
from fastapi import FastAPI
from fastapi.testclient import TestClient

import core
import social as s


class Social(unittest.TestCase):
    def setUp(self):
        temporary=tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.enterContext(patch.object(core,"DATA",Path(temporary.name)))
        self.enterContext(patch.dict(os.environ,GOOGLE_CLIENT_ID="test-client",
                        GOOGLE_CLIENT_SECRET="dummy-secret",ZFLOW_URL="http://127.0.0.1:8000",
                        ZFLOW_TOKEN_KEY=Fernet.generate_key().decode()))
        self.http=self.enterContext(patch("social.httpx.request",side_effect=AssertionError("rede proibida")))
        self.enterContext(patch("social.time.sleep"))
        self.path=core.DATA/"mock.mp4"
        self.path.write_bytes(b"abcd")
        s.init()

    def link(self,expiry=3600):
        with patch("social.request",return_value={"items":[{"id":"chan","snippet":{"title":"Canal"}}]}):
            s.persist("a","YouTube",{"access_token":"dummy-token","refresh_token":"dummy-refresh","expires_in":expiry})
        return s.list_accounts("a")[0]["id"]

    def test_callback(self):
        app=FastAPI()
        app.include_router(s.router)
        with TestClient(app,follow_redirects=False) as client, patch("social.user",return_value="a"):
            url=client.post("/api/social/connect/YouTube").json()["url"]
            state=parse_qs(urlsplit(url).query)["state"][0]
            path="/api/social/callback/YouTube?code=test&state="+state
            self.assertEqual(client.get(path+"bad").status_code,400)
            with patch("social.exchange",return_value={"access_token":"dummy-token"}), patch(
                "social.request",return_value={"items":[{"id":"chan","snippet":{"title":"Canal"}}]}):
                self.assertEqual(client.get(path).status_code,303)
            self.assertEqual(client.get(path).status_code,400)
            self.assertNotIn("dummy",client.get("/api/accounts").text)

    def test_protection(self):
        aid=self.link()
        self.assertEqual(s.list_accounts("b"),[])
        with self.assertRaises(s.SocialError):
            s.credentials("b",aid)
        with s.db() as c:
            self.assertNotIn(b"dummy",c.execute("SELECT secret FROM social_accounts").fetchone()[0])
        with self.assertRaises(s.SocialError):
            s.grant_check(s.SCOPE["YouTube"],"youtube.upload")

    def test_expired(self):
        aid=self.link(-100)
        self.assertFalse(s.list_accounts("a")[0]["active"])
        with patch("social.exchange",return_value={"access_token":"fresh","expires_in":3600}):
            self.assertEqual(s.credentials("a",aid)[2],"fresh")
        self.assertTrue(s.list_accounts("a")[0]["active"])

    def test_rate_limit(self):
        aid=self.link()
        self.http.side_effect=[httpx.Response(429,headers={"Retry-After":"135"})]
        with self.assertRaises(s.SocialError) as e:
            s.publish("a",aid,self.path,{})
        self.assertTrue(e.exception.safe_retry)
        self.assertEqual(e.exception.retry_after,135)

    def test_ambiguous(self):
        aid=self.link()
        with patch("social.check_profile"),patch("social.youtube",side_effect=s.SocialError("Conexão interrompida.",retry=60)):
            with self.assertRaises(s.SocialError) as e:
                s.publish("a",aid,self.path,{})
        self.assertTrue(e.exception.uncertain)
        self.assertFalse(e.exception.safe_retry)

    def test_youtube(self):
        self.http.side_effect=[
            httpx.Response(200,headers={"Location":"https://www.googleapis.com/upload/mock"}),
            httpx.ReadTimeout("timeout"),httpx.Response(308,headers={"Range":"bytes=0-1"}),
            httpx.Response(201,json={"id":"123"}),
            httpx.Response(200,json={"items":[{"status":{"privacyStatus":"private","uploadStatus":"processed"}}]})]
        out=s.youtube("dummy",self.path,dict(title="Teste",privacy="private",children=False))
        self.assertEqual(out["id"],"123")
        self.assertEqual(self.http.call_args_list[3].kwargs["content"],b"cd")

    def test_meta(self):
        with patch("social.request",side_effect=[{"id":"1"},{"status_code":"FINISHED"},{"id":"2"},
                  {"id":"2","permalink":"https://www.instagram.com/reel/example/"}]):
            self.assertEqual(s.instagram("ig","dummy",{"media_url":"https://example.org/video.mp4"})["id"],"2")
        with patch("social.request",side_effect=[{"video_id":"3","upload_url":"https://rupload.facebook.com/mock"},
                  {"success":True},{"success":True},{"status":{"video_status":"ready","publishing_phase":{"status":"complete"}}}]):
            self.assertEqual(s.facebook("fb","dummy",self.path,{})["id"],"3")

    def test_metrics_omit_missing_values(self):
        with patch("social.request",return_value={"items":[{"statistics":{"viewCount":"0","likeCount":"7"}}]}):
            self.assertEqual(s.measurements("YouTube","dummy","123"),{"Visualizações":0,"Curtidas":7})
        with patch("social.request",return_value={}):
            self.assertEqual(s.measurements("Pinterest","dummy","123"),{})

    def test_foreign_upload_target(self):
        self.http.side_effect=[httpx.Response(200,headers={"Location":"https://googleapis.com.example.org/unsafe"})]
        with self.assertRaises(s.SocialError):
            s.youtube("dummy",self.path,dict(title="Teste",privacy="private",children=False))
        self.assertEqual(self.http.call_count,1)

    def test_pinterest(self):
        with patch("social.request",side_effect=[{"media_id":"m","upload_url":"https://example.org/mock",
                   "upload_parameters":{}},None,{"status":"succeeded"},{"id":"4"},{"id":"4"}]):
            self.assertEqual(s.pinterest("dummy",self.path,dict(board="999",title="Teste"))["id"],"4")


if __name__=="__main__":
    unittest.main()
