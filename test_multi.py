"""Testes de roteamento com contas sintéticas, sem acesso às redes."""
from datetime import date,timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
import os,unittest,httpx
from unittest.mock import patch
from cryptography.fernet import Fernet
from fastapi import HTTPException,FastAPI
from fastapi.testclient import TestClient
from urllib.parse import urlsplit,parse_qs
import core,schedule as s,social as api

class Multi(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.object(core,"DATA",Path(self.enterContext(TemporaryDirectory()))))
        self.enterContext(patch.dict(os.environ,ZFLOW_TOKEN_KEY=Fernet.generate_key().decode(),
            ZFLOW_URL="https://test.invalid",META_VERSION="v23.0",
            **{prefix+key:"stub" for prefix in set(api.PREFIX.values()) for key in ("_CLIENT_ID","_CLIENT_SECRET")}))
        self.enterContext(patch('social.httpx.request',side_effect=AssertionError('rede proibida')))
        core.init()
        api.init()
        s.init()
        self.uid=core.ident()
        mid=core.ident()
        with core.db() as c:
            c.execute("INSERT INTO users(id) VALUES (?)",(self.uid,))
            c.execute("INSERT INTO media(id,uid,meta) VALUES (?,?,?)",(mid,self.uid,'{"authorized":true}'))
        (core.folder(self.uid)/mid).write_bytes(b"video")
        for network in s.NETWORKS:
            for n in range(15):
                remote=network+str(n)
                token={"access_token":"token-"+remote}
                with patch.object(api,'profiles',return_value=[(remote,"Mesmo nome",token)]):
                    api.persist(self.uid,network,token)
        self.rows=api.list_accounts(self.uid)
        start=date.today()+timedelta(days=2)
        self.q=s.Plan(ids=[mid],targets=[s.Target(platform=a["platform"],account=a["id"],times=["10:00"],
            board=str(i+100) if a["platform"]=="Pinterest" else "") for i,a in enumerate(self.rows)],
            start=start,end=start,children=False,media_url='https://test.invalid/video.mp4',consent=True)

    def test_all(self):
        self.assertEqual(len(self.rows),75)
        self.assertFalse(api.list_accounts("outro"))
        for a in self.rows:
            self.assertEqual(api.credentials(self.uid,a["id"]),(a["platform"],a["remote"],"token-"+a["remote"]))
        preview=s.create(self.uid,self.q,False)
        self.q.signature=preview["signature"]
        self.assertEqual(s.create(self.uid,self.q,True)["count"],75)
        for i,a in enumerate(self.rows):
            if a["platform"]=="Pinterest":
                self.assertEqual(preview["rows"][i]["board"],str(i+100))
        with core.db() as c:
            c.execute("UPDATE publications SET due=?",(s.now()-1,))
        with patch.object(api,'publish',return_value={"id":"ok"}) as send:
            for _ in range(76):s.tick()
            self.assertEqual(send.call_count,60)
            self.assertEqual({(x.args[1],x.args[3]["profile_id"]) for x in send.call_args_list},
                {(a["id"],a["remote"]) for a in self.rows if a["platform"]!="TikTok"})
        self.assertEqual(sum(p["status"]=="manual" for p in s.posts(self.uid)),15)

    def test_750_destinations_in_one_day(self):
        """Ten synthetic videos per account, without contacting any platform."""
        ids=[self.q.ids[0]]
        with core.db() as c:
            for _ in range(9):
                mid=core.ident()
                c.execute("INSERT INTO media(id,uid,meta) VALUES (?,?,?)",
                          (mid,self.uid,'{"authorized":true}'))
                (core.folder(self.uid)/mid).write_bytes(b"video")
                ids.append(mid)
        for index,mid in enumerate(ids):
            plan=self.q.model_copy(deep=True)
            plan.ids=[mid]
            for target in plan.targets:
                target.times=[f"{8+index:02d}:00"]
            plan.signature=s.create(self.uid,plan,False)["signature"]
            self.assertEqual(s.create(self.uid,plan,True)["count"],75)
        rows=s.posts(self.uid)
        self.assertEqual(len(rows),750)
        self.assertEqual(len({(p["account"],p["due"]) for p in rows}),750)
        self.assertEqual({sum(p["account"]==a["id"] for p in rows) for a in self.rows},{10})
        self.assertEqual({sum(p["platform"]==n for p in rows) for n in s.NETWORKS},{150})

    def test_switch(self):
        a,b=self.q.targets[:2]
        self.q.targets=[a]
        self.q.signature=s.create(self.uid,self.q,False)["signature"]
        self.q.targets=[b]
        with self.assertRaises(HTTPException): s.create(self.uid,self.q,True)
        self.assertFalse(s.posts(self.uid))
        self.q.signature=s.create(self.uid,self.q,False)["signature"]
        s.create(self.uid,self.q,True)
        self.assertEqual([p["account"] for p in s.posts(self.uid)],[b.account])
        a.platform="YouTube" if a.platform!="YouTube" else "Facebook"
        self.q.targets=[a]
        with self.assertRaises(HTTPException): s.create(self.uid,self.q,False)
        a.account="outra-conta"
        with self.assertRaises(HTTPException): s.create(self.uid,self.q,False)

    def test_providers(self):
        with patch.object(api,"request",return_value={"items":[{"id":"A"},{"id":"B"}]}):
            with self.assertRaises(api.SocialError):api.check_profile("YouTube","B","stub")
        user={"data":{"user":{"open_id":"perfil","display_name":"Conta"}},"error":{"code":"ok"}}
        with patch.object(api,"request",return_value=httpx.Response(200,json=user)):
            token={"open_id":"perfil","access_token":"stub"}
            self.assertEqual(list(api.profiles("TikTok",token))[0][:2],("perfil","Conta"))
            with self.assertRaises(api.SocialError):api.check_profile("TikTok","outra","stub")
        self.q.targets=[t for t in self.q.targets if t.platform=="Pinterest"]
        self.q.board="999"
        self.q.targets[1].board=""
        with self.assertRaises(HTTPException):s.create(self.uid,self.q,False)

    def test_tiktok_refresh_and_relink(self):
        app=FastAPI()
        app.include_router(api.router)
        with TestClient(app,follow_redirects=False) as c,patch.object(api,'user',return_value='another'):
            for n in list(range(15))+[14]:
                auth=c.post('/api/social/connect/TikTok').json()['url']
                query=parse_qs(urlsplit(auth).query)
                assert query['client_key']==['stub'] and query['scope']==['user.info.basic']
                path='/api/social/callback/TikTok?code=dummy&state='+query['state'][0]
                token={'open_id':str(n),'access_token':'mock'+str(n),'refresh_token':'refresh','scope':'user.info.basic','expires_in':86400}
                info={'error':{'code':'ok'},'data':{'user':{'open_id':str(n),'display_name':'Nome igual'}}}
                with patch('social.httpx.request',side_effect=[httpx.Response(200,json=token),httpx.Response(200,json=info)]) as net:
                    assert c.get(path).status_code==303
                    assert net.call_args_list[1].kwargs['headers']['Authorization']=='Bearer mock'+str(n)
                    assert c.get(path).status_code==400
            data=c.get('/api/accounts').json()['accounts']
            assert len(data)==15
            for a in data:
                assert api.credentials('another',a['id'])[2]=='mock'+a['remote']
            with patch('social.httpx.request',return_value=httpx.Response(200,json={**token,'access_token':'updated'})):
                aid=next(a['id'] for a in data if a['remote']=='14')
                assert api.credentials('another',aid,True)[2]=='updated'

