"""No live providers. Exercise API persistence, account isolation and slot selection."""
from datetime import date, timedelta
from tempfile import TemporaryDirectory
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch
from fastapi import FastAPI
from fastapi.testclient import TestClient

import core
import schedule as agenda
import social


class Insights(TestCase):
    def setUp(self):
        self.enterContext(patch.object(core, "DATA", Path(self.enterContext(TemporaryDirectory()))))
        core.init()
        agenda.init()
        social.init()
        app=FastAPI()
        app.include_router(social.router)
        self.client=self.enterContext(TestClient(app))
        self.session=self.enterContext(patch("social.user",return_value="owner"))
        self.enterContext(patch("social.credentials",return_value=("YouTube","yt","mock")))
        self.transport=self.enterContext(patch("social.request"))
        self.enterContext(patch("social.httpx.request",side_effect=AssertionError("Rede não autorizada")))
        self.start=date.today()+timedelta(days=2)
        with core.db() as c:
            for i in range(6):
                stamp=agenda.local_stamp(self.start-timedelta(days=i+4),"08:00" if i<3 else "16:00",agenda.TZ)
                c.execute("""INSERT INTO publications
                    (id,uid,media_id,platform,account,destination,due,status,info,batch,actual,remote_id)
                    VALUES(?,'owner','m','YouTube','acc','acc',?,'published','{}','b',?,?)""",
                    (str(i),stamp,stamp,str(i)))

    def capture(self,index,num):
        self.transport.return_value={"items":[{"statistics":{"viewCount":str(num)}}]}
        r=self.client.post("/api/social/metrics/"+str(index))
        self.assertEqual(r.status_code,200)

    def propose(self,account="acc"):
        plan=agenda.Plan(ids=["m"],targets=[agenda.Target(platform="YouTube",account=account,times=["08:00","16:00"])],
                         mode="history",start=self.start,end=self.start,children=False)
        notes=[]
        with core.db() as c:
            rows,_,_=agenda.build(c,"owner",plan,{account:{"platform":"YouTube","name":"Canal","active":True}},notes)
        return rows[0]["due"],notes[0]

    def test_history(self):
        self.capture(0,0)
        self.capture(0,13)
        self.capture(0,"indisponível")
        social.init()
        url="/api/social/insights"
        self.assertEqual([row["metrics"]["Visualizações"] for row in self.client.get(url+"/0").json()["items"]],[13,0])
        self.assertEqual(self.client.get(url).json()["items"][0]["metrics"],{"Visualizações":13})
        self.session.return_value="another"
        self.assertFalse(self.client.get(url+"/0").json()["items"])
        self.assertFalse(self.client.get(url).json()["items"])
        self.assertEqual(self.client.post("/api/social/metrics/0").status_code,404)

    def test_ranking(self):
        for i,views in enumerate([6,10,900,31,32,33]):
            self.capture(i,views)
        due,note=self.propose()
        self.assertIn("T19:00",due)
        self.assertIn("Mediana",note)
        self.assertIn("equilibrada",self.propose("another")[1])

    def test_minimum_unique(self):
        for _ in range(5):
            self.capture(1,19)
            self.capture(3,21)
        due,note=self.propose()
        self.assertIn("T11:00",due)
        self.assertIn("equilibrada",note)
        self.assertIn("assistido",self.propose("")[1])
