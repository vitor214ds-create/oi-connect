"""Com a porta 8000 livre. Usa dados temporários e publicação assistida sem envio."""
import os,sys,subprocess,time,tempfile,urllib.request,shutil
from contextlib import contextmanager,closing
from pathlib import Path
from playwright.sync_api import sync_playwright
from test_flow import sample

URL='http://127.0.0.1:8000'

@contextmanager
def tempdir_retry():
    path=tempfile.mkdtemp()
    try:
        yield path
    finally:
        for attempt in range(20):
            try:
                shutil.rmtree(path)
                break
            except PermissionError:
                if attempt==19: raise
                time.sleep(.5)

def run(tmp):
    with sync_playwright() as pw:
        browser=pw.chromium.launch()
        page=browser.new_page(viewport={'width':1366,'height':900},locale='pt-BR')
        errors=[]
        page.on('pageerror',lambda err:errors.append(str(err)))
        page.on('console',lambda m:errors.append(m.text) if m.type=='error' else None)
        page.on('response',lambda r:errors.append(f'{r.status} {r.url}') if r.status>=400 else None)
        page.set_default_timeout(20000)
        page.goto(URL)
        page.click('[data-auth=register]')
        page.fill('[name=email]','qa@example.org')
        page.fill('[name=password]','Exemplo-Somente-QA')
        page.click('form button')
        page.click('section>button.primary')
        page.wait_for_selector('#workspace .hero')
        out=Path('dist/screens')
        out.mkdir(parents=True,exist_ok=True)
        page.screenshot(path=out/'painel.png')
        page.click('#nav a[href="#import"]')
        page.set_input_files('#imp-files',dict(name='Teste.mp4',mimeType='video/mp4',buffer=sample(0)))
        page.check('#imp-rights')
        page.click('#imp-send')
        page.get_by_text('Importado',exact=True).wait_for()
        page.click('#nav a[href="#editor"]')
        page.click('#ze-preview')
        page.get_by_text('Prévia renderizada',exact=False).wait_for()
        page.click('#ze-export')
        import sqlite3
        with closing(sqlite3.connect(Path(tmp)/'studio.db')) as db:
            uid=db.execute("select id from users where email='qa@example.org'").fetchone()[0]
            for n in range(15):
                db.execute("INSERT INTO social_accounts VALUES (?,?,?,?,?,?,?,?,?)",
                    (f"stub-{n}",uid,"Facebook",f"perfil-{n:02}","Nome igual","",None,0,b"stub"))
            db.commit()
        page.click('[data-action=schedule]',timeout=60000)
        page.select_option('#pick-net','Facebook')
        page.fill('#pick-search','perfil-14')
        page.check('#destinations [name=target]:visible')
        page.click('[data-days="1"]')
        page.click('#workspace button[type=submit]')
        page.wait_for_selector('#approve')
        assert 'perfil-14' in page.inner_text('#plan')
        page.click('#picked [data-remove]')
        assert not page.locator('#approve').count()
        page.fill('#pick-search','perfil-12')
        page.check('#destinations [name=target]:visible')
        page.click('#workspace button[type=submit]')
        page.wait_for_selector('#approve')
        assert 'perfil-12' in page.inner_text('#plan') and 'perfil-14' not in page.inner_text('#plan')
        page.click('#pick-clear')
        page.fill('#pick-search','')
        page.select_option('#pick-net','')
        print('Seleção e troca entre 15 perfis homônimos verificadas',flush=True)
        page.check('[name=target][value="0"]')
        page.click('[data-days="1"]')
        page.click('#workspace button[type=submit]')
        page.check('#approve')
        page.click('#commit')
        page.wait_for_url('**/#scheduled')
        page.wait_for_selector('#results')
        page.click('#nav a[href="#library"]')
        page.click('#lib-list summary')
        page.uncheck('#lib-list [name=authorized]')
        with page.expect_response('**/api/metadata') as update:
            page.click('#lib-list form button')
        assert update.value.ok
        page.click('#nav a[href="#scheduled"]')
        page.wait_for_selector('#results')
        records=page.request.get(URL+'/api/state').json()['posts']
        assert len(records)==1 and records[0]['status']=='paused'
        routes=page.locator('#nav a').evaluate_all('(a)=>a.map(x=>x.hash)')
        assert len(routes)==18
        for route in routes:
            page.goto(URL+'/'+route)
            page.wait_for_function("key=>document.querySelector('#nav a.active')?.hash===key && document.querySelector('#workspace')?.innerText.length>0",arg=route)
            for w in [360,390,430,768,1024,1366,1440,1920]:
                page.set_viewport_size(dict(width=w,height=900))
                delta=page.evaluate('document.documentElement.scrollWidth-innerWidth')
                if delta>1: errors.append(f'{route} {w}px transbordou {delta}px')
                if w in (390,1366): page.screenshot(path=out/f'{route[1:]}-{w}.png',full_page=True)
            print(route,flush=True)
        browser.close()
        assert not errors,errors

if __name__=='__main__':
    import socket,signal
    with socket.socket() as sock: sock.bind(('127.0.0.1',8000))
    with tempdir_retry() as tmp:
        from cryptography.fernet import Fernet
        env={**os.environ,'ZFLOW_DATA':tmp,'ZFLOW_URL':URL,'ZFLOW_TOKEN_KEY':Fernet.generate_key().decode(),
             'META_VERSION':'v23.0','META_CLIENT_ID':'stub','META_CLIENT_SECRET':'stub'}
        flags=subprocess.CREATE_NEW_PROCESS_GROUP if os.name=='nt' else 0
        server=subprocess.Popen([sys.executable,'start.py','--no-browser'],env=env,creationflags=flags)
        try:
            for _ in range(60):
                if server.poll()!=None: raise RuntimeError('Servidor indisponível.')
                try:
                    with urllib.request.urlopen(URL,timeout=1): break
                except OSError: time.sleep(.25)
            run(tmp)
        finally:
            pids=[]
            if sys.platform.startswith('linux'):
                rows=subprocess.check_output(['ps','-eo','ppid=,pid='],text=True).splitlines()
                pids=[pid for parent,pid in map(str.split,rows) if int(parent)==server.pid]
            if os.name=='nt':
                server.send_signal(signal.CTRL_BREAK_EVENT)
            else:
                server.terminate()
            server.wait(timeout=15)
            assert not any(Path(f'/proc/{pid}').exists() for pid in pids), 'Worker órfão após SIGTERM'

