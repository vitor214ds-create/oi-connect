"""Isolated database, generated identifiers and mocked networks only."""
from datetime import date, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from concurrent.futures import ThreadPoolExecutor
from fastapi import HTTPException
import core
import schedule as s
import social


class Agenda(TestCase):
    def setUp(self):
        self.enterContext(patch.object(core,"DATA",Path(self.enterContext(TemporaryDirectory()))))
        core.init()
        s.init()
        self.uid=core.ident()
        self.ids=[core.ident() for i in range(300)]
        with core.db() as c:
            c.execute("INSERT INTO users(id) VALUES (?)",(self.uid,))
            for mid in self.ids:
                c.execute("INSERT INTO media(id,uid,meta) VALUES (?,?,?)",(mid,self.uid,'{"authorized":true}'))
                (core.folder(self.uid)/mid).write_bytes(b"test")
        self.api=self.enterContext(patch.object(social,'publish',side_effect=AssertionError("sem rede")))
        self.enterContext(patch.object(social,'list_accounts',return_value=[{"platform":"YouTube","id":"YT","active":True}]))
        self.start=date.today()+timedelta(days=2)

    def plan(self,n=1,automatic=False):
        times=[f"{i:02d}:00" for i in range(7,17)]
        targets=[s.Target(platform=network,times=times) for network in sorted(s.NETWORKS)]
        if automatic:
            targets=[s.Target(platform="YouTube",account="YT",times=times)]
        return s.Plan(ids=self.ids[:n],start=self.start,end=self.start+timedelta(days=29),
                      targets=targets,children=False,consent=True)

    def submit(self,q):
        result=s.create(self.uid,q,False)
        q.signature=result["signature"]
        return s.create(self.uid,q,True)["count"]

    def test_batches(self):
        for i,n in enumerate((10,70,300)):
            q=self.plan(n)
            q.start+=timedelta(days=30*i)
            q.end+=timedelta(days=30*i)
            self.assertEqual(self.submit(q),n*5)
            with self.assertRaises(HTTPException):
                s.create(self.uid,q,True)
        self.assertEqual(len(s.posts(self.uid)),1900)
        self.api.assert_not_called()

    def test_date_conflict_isolation_and_edit(self):
        q=self.plan(2)
        q.targets=q.targets[:1]
        with self.assertRaises(HTTPException):
            s.create(core.ident(),q,False)
        self.submit(q)
        a,b=s.posts(self.uid)
        self.assertIn("T10:00",a["due"])
        self.assertFalse(s.posts("other"))
        with self.assertRaises(HTTPException):
            s.edit(self.uid,s.Edit(ids=[a["id"]],action="move",local=str(q.start)+"T08:00"))
        s.edit(self.uid,s.Edit(ids=[a["id"],b["id"]],action="shift",days=1))
        s.edit(self.uid,s.Edit(ids=[b["id"]],action="cancel"))
        self.assertEqual(s.posts(self.uid)[1]["status"],"canceled")
        with self.assertRaises(HTTPException):
            s.local_stamp(date(2026,3,8),"02:30","America/New_York")

    def test_manual_confirmation(self):
        q=self.plan()
        q.targets=[s.Target(platform="TikTok",times=["07:00"])]
        self.submit(q)
        s.init()
        with patch("schedule.now",return_value=s.local_stamp(q.start,"07:01",q.tz)):
            s.tick()
            p=s.posts(self.uid)[0]
            self.assertEqual(p["status"],"manual")
            with self.assertRaises(HTTPException):
                s.edit(self.uid,s.Edit(ids=[p["id"]],action="confirm",url="https://eviltiktok.com/a"))
            s.edit(self.uid,s.Edit(ids=[p["id"]],action="confirm",url="https://www.tiktok.com/@abc/video/1"))
        self.assertEqual(s.posts(self.uid)[0]["status"],"manual_done")
        self.api.assert_not_called()

    def test_concurrent(self):
        q=self.plan(automatic=True)
        self.submit(q)
        self.api.side_effect=None
        self.api.return_value={"id":"simulado"}
        with patch("schedule.now",return_value=s.local_stamp(q.start,"07:01",q.tz)):
            with ThreadPoolExecutor(max_workers=6) as ex:
                list(ex.map(lambda _:s.tick(),range(6)))
        self.api.assert_called_once()
        self.assertEqual(s.posts(self.uid)[0]["status"],"published")

    def test_safe_retry_and_uncertain_result(self):
        q=self.plan(automatic=True)
        self.submit(q)
        self.api.side_effect=[social.SocialError("429",retry=120),ConnectionError()]
        start=s.local_stamp(q.start,"07:01",q.tz)
        with patch("schedule.now",return_value=start) as current:
            s.tick()
            current.return_value+=119
            s.tick()
            self.assertEqual(self.api.call_count,1)
            current.return_value+=1
            s.tick()
            s.init()
            s.tick()
        self.assertEqual(self.api.call_count,2)
        self.assertEqual(s.posts(self.uid)[0]["status"],"uncertain")

    def test_access(self):
        q=self.plan(2,automatic=True)
        self.submit(q)
        self.api.side_effect=social.SocialError("401",auth=True)
        with patch("schedule.now",return_value=s.local_stamp(q.start,"07:01",q.tz)):
            s.tick()
        self.assertEqual([p["status"] for p in s.posts(self.uid)],["paused","paused"])

    def test_late(self):
        self.submit(self.plan(1,automatic=True))
        with patch("schedule.now",return_value=s.local_stamp(self.start,"10:00",s.TZ)):
            s.tick()
        self.assertEqual(s.posts(self.uid)[0]["status"],"paused")
        self.api.assert_not_called()

    def test_http_confirmation(self):
        from fastapi import FastAPI
        from fastapi.testclient import TestClient
        app=FastAPI()
        app.include_router(s.router)
        with TestClient(app) as client, patch.object(s,"user",return_value=self.uid):
            payload=self.plan().model_dump(mode="json")
            payload["consent"]=False
            preview=client.post("/api/posts/preview",json=payload)
            self.assertEqual(preview.status_code,200)
            payload["signature"]=preview.json()["signature"]
            self.assertEqual(client.post("/api/posts/commit",json=payload).status_code,409)
            payload["consent"]=True
            self.assertEqual(client.post("/api/posts/commit",json={**payload,"title":"Alteração após prévia"}).status_code,409)
            self.assertEqual(client.post("/api/posts/commit",json=payload).json()["count"],5)
            pid=s.posts(self.uid)[0]["id"]
            self.assertEqual(client.post("/api/posts/edit",json={"ids":[pid],"action":"cancel"}).status_code,200)
            self.assertEqual(client.get("/api/posts/"+pid+"/history").json()[-1]["status"],"canceled")

    def test_stale(self):
        self.submit(self.plan(automatic=True))
        with core.db() as c:
            c.execute("UPDATE publications SET status='sending',started=?",(s.now()-3700,))
        s.tick()
        self.assertEqual(s.posts(self.uid)[0]["status"],"uncertain")
        self.api.assert_not_called()

    def test_revoked_original_and_export(self):
        q=self.plan(automatic=True)
        export=core.ident()
        with core.db() as c:
            c.execute("insert into jobs(id,uid,media_id,config,status) values(?,?,?,'{}','ready')",(export,self.uid,q.ids[0]))
            (core.folder(self.uid)/export).write_bytes(b'teste')
        q.ids=[export]
        self.submit(q)
        with core.db() as c:
            c.execute("""update media set meta='{"authorized":false}' where uid=?""",(self.uid,))
        with patch("schedule.now",return_value=s.local_stamp(q.start,"07:01",q.tz)):
            s.tick()
        self.api.assert_not_called()
        self.assertEqual(s.posts(self.uid)[0]['status'],'paused')
        for mid in (self.ids[0],export):
            q.ids=[mid]
            with self.assertRaises(HTTPException):
                s.create(self.uid,q,False)

    def test_youtube_validation_before_submission(self):
        plan=self.plan(automatic=True)
        plan.title='Antes < depois'
        with self.assertRaises(HTTPException):
            s.create(self.uid,plan,False)
        self.api.assert_not_called()
