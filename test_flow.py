"""Teste destrutivo somente em pasta temporária, sem contas externas."""
import tempfile,os,subprocess as sp,sys,time,io,hashlib
from pathlib import Path
from fastapi.testclient import TestClient
from PIL import Image

def sample(i):
    size=['320x180','180x320','240x240'][i%3]
    return sp.check_output(['ffmpeg','-loglevel','error','-f','lavfi','-i','testsrc2=size='+size+':rate=12','-f','lavfi','-i',f'sine=frequency={300+i}','-t','1','-c:v','libx264','-threads','1','-c:a','aac','-movflags','frag_keyframe+empty_moov','-f','mp4','-'])

def upload(c,i,buf):
    k=hashlib.sha256(buf).hexdigest()
    url='/api/upload/'+k
    for pos,chunk in [(0,buf[:300]),(300,buf[300:])]:
        if not chunk: continue
        assert c.get(url).json()['offset']==pos
        assert c.post(url,params={'offset':pos,'total':len(buf)},files={'file':('x',chunk)}).is_success
    return c.post('/api/finish/'+k,json={'size':len(buf),'name':f'vídeo {i}.mp4','authorized':True})

def run():
    import app,core,media_engine,worker
    auth=dict(email='studio@example.org',password='Senha de teste segura')
    with TestClient(app.app) as c:
        assert c.get('/api/state').status_code==401
        recovery=c.post('/api/auth/register',json=auth).json()['recovery']
        c.post('/api/auth/logout',json={})
        assert c.post('/api/auth/login',json=auth).is_success
        assert c.post('/api/settings',headers={'Origin':'https://example.org'},json={}).status_code==403
        assert upload(c,0,b'invalid').status_code==400
        ids=[]
        for i in range(10):
            buf=sample(i)
            result=upload(c,i,buf)
            assert result.is_success,result.text
            ids.append(result.json()['id'])
        assert upload(c,9,buf).json()['duplicate']
        assert len(c.get('/api/state').json()['media'])==10
        png=io.BytesIO()
        Image.new('RGB',(90,90),'red').save(png,'PNG')
        logo=c.post('/api/logo',files={'file':('logo.png',png.getvalue())}).json()['logo']
        cfg={'logo':logo,'name':'Z Studio','width':1080,'height':1920,'srt':'1\n00:00:00,000 --> 00:00:00,900\nOlá!'}
        url=c.post('/api/preview',json={'id':ids[0],'config':cfg}).json()['url']
        preview=c.get(url).content
        payload=dict(ids=ids,config=cfg)
        jobs=c.post('/api/render',json=payload).json()['jobs']
        assert jobs==c.post('/api/render',json=payload).json()['jobs']
        c.post('/api/queue',json={'action':'pause'})
        assert not worker.run_one()
        c.post('/api/queue',json={'action':'resume'})
        print('Autenticação, 10 uploads, retomada, logo, prévia e deduplicação OK',flush=True)
        p=sp.Popen([sys.executable,'worker.py'])
        try:
            for _ in range(300):
                if any(j['status']=='running' for j in c.get('/api/state').json()['jobs']):break
                time.sleep(.05)
            else: raise AssertionError('worker indisponível')
        finally:
            p.kill()
            p.wait()
    with TestClient(app.app) as c:
        c.post('/api/auth/login',json=auth)
        worker.recover()
        for _ in range(10): assert worker.run_one()
        state=c.get('/api/state').json()
        assert all(j['status']=='ready' for j in state['jobs']),state['jobs']
        assert max(j['attempts'] for j in state['jobs'])==2
        out=c.get('/api/media/'+jobs[0]+'/file').content
        def frames(data):
            path=core.DATA/'test.mp4'
            path.write_bytes(data)
            m=media_engine.probe(path)
            assert m['width']==1080 and m['height']==1920 and abs(m['duration']-m['audio_duration'])<.12
            return sp.check_output(['ffmpeg','-loglevel','error','-i',str(path),'-f','framemd5','-'])
        assert frames(preview)==frames(out)
        from datetime import date,timedelta
        tomorrow=str(date.today()+timedelta(days=1))
        plan=dict(ids=[jobs[0],ids[0]],targets=[dict(platform='Instagram',times=['10:00','11:00'])],
                  start=tomorrow,end=tomorrow,consent=True)
        plan['signature']=c.post('/api/posts/preview',json=plan).json()['signature']
        assert c.post('/api/posts/commit',json=plan).json()['count']==2
        assert c.post('/api/metadata',json=dict(ids=ids[:1],authorized=False)).is_success
        assert [p['status'] for p in c.get('/api/state').json()['posts']]==['paused','paused']
        assert c.post('/api/posts/preview',json=plan).status_code==409
        assert c.post('/api/metadata',json=dict(ids=ids[:1],authorized=True)).is_success
        assert all(p['status']=='paused' for p in c.get('/api/state').json()['posts'])
        import zipfile
        bundle=c.post('/api/export',json={'ids':[jobs[0],ids[0]]}).json()['url']
        with zipfile.ZipFile(io.BytesIO(c.get(bundle).content)) as z:
            assert len(z.namelist())==2 and z.testzip() is None
        assert not c.get(bundle).is_success
        print('Pausa imediata do original e da exportação e ZIP de uso único OK')
        assert c.post('/api/auth/recover' ,json={**auth,'code':recovery}).is_success
        c.post('/api/auth/register',json={**auth,'email':'outro@example.org'})
        assert not c.get('/api/state').json()['media']
        for i in (jobs[0],ids[0]):
            assert c.get('/api/media/'+i+'/file').status_code==404
        print('10 renders, reinício, igualdade quadro a quadro, A/V, recuperação e isolamento OK')

if __name__=='__main__':
    with tempfile.TemporaryDirectory() as path:
        os.environ['ZFLOW_DATA']=path
        run()
