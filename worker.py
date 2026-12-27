import logging, threading, subprocess, os, time, json, sys
from contextlib import contextmanager
import core, media_engine, schedule, social
from core import db,event,folder,options,source,DATA

@contextmanager
def exclusive():
    with open(DATA/'worker.lock','a+b') as fp:
        fp.seek(0)
        if os.name=='nt':
            import msvcrt
            msvcrt.locking(fp.fileno(),msvcrt.LK_NBLCK,1)
        else:
            import fcntl
            fcntl.flock(fp,fcntl.LOCK_EX|fcntl.LOCK_NB)
        yield

def recover():
    with db() as c:
        c.execute("update jobs set status='queued',progress=0 where status='running'")
    for p in DATA.glob('*/*.part.mp4'):
        try: p.unlink()
        except OSError: pass

def run_one():
    with db() as c:
        c.execute('begin immediate')
        job=c.execute("""select j.*,m.name from jobs j join users u on u.id=j.uid join media m on m.id=j.media_id
            where j.status='queued' and u.paused=0 order by j.priority desc,j.created limit 1""").fetchone()
        if not job: return False
        uid,j=job['uid'],job['id']
        c.execute("update jobs set status='running',started=?,attempts=attempts+1,progress=0 where id=?",(time.time(),j))
    out=folder(uid)/(j+'.part.mp4')
    def progress(n):
        with db() as c:
            if not c.execute("update jobs set progress=? where id=? and status='running'",(min(99,max(0,float(n))),j)).rowcount:
                raise InterruptedError()
    try:
        media_engine.render(source(uid,job['media_id']),out,options(uid,json.loads(job['config'])),progress)
        progress(99)
        with db() as c:
            if c.execute("update jobs set status='ready',progress=100,finished=? where id=? and status='running'",(time.time(),j)).rowcount:
                out.replace(folder(uid)/j)
                event(c,uid,'Exportação pronta · '+job['name'])
    except Exception as e:
        msg=str(e)[:220] if isinstance(e,ValueError) else 'Falha ao converter ou validar o arquivo. Verifique os codecs, o disco e os ajustes.'
        with db() as c:
            if c.execute("update jobs set status='failed',error=?,finished=? where id=? and status='running'",(msg,time.time(),j)).rowcount:
                event(c,uid,'Falha · '+job['name']+' · '+msg)
    finally:
        out.unlink(missing_ok=True)
    return True

def loop(fn,delay):
    while True:
        try: fn()
        except Exception as ex: logging.error('%s: %s',fn.__name__,type(ex).__name__)
        time.sleep(delay)

def beat():
    with db() as c:
        c.execute("insert or replace into heartbeat values('worker',?)",(time.time(),))
        c.execute('delete from sessions where expires<?',(time.time(),))
    for pattern in ('*/*.preview.mp4','*/*.zip','*/*.upload'):
        for f in DATA.glob(pattern):
            if f.stat().st_mtime<time.time()-(86400*3 if pattern.endswith('upload') else 3600):
                f.unlink(missing_ok=True)

def main():
    core.init()
    social.init()
    schedule.init()
    with exclusive():
        recover()
        for fn,delay in [(beat,5),(schedule.tick,1)]:
            threading.Thread(target=loop,args=(fn,delay),daemon=True).start()
        loop(run_one,.5)

if __name__=='__main__': main()
