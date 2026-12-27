"""Build estático isolado, sem API, contas ou dados reais."""
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from threading import Thread
from functools import partial
from playwright.sync_api import sync_playwright

if __name__=='__main__':
    server=ThreadingHTTPServer(('127.0.0.1',0),partial(SimpleHTTPRequestHandler,directory='dist'))
    Thread(target=server.serve_forever,daemon=True).start()
    with sync_playwright() as p:
        browser=p.chromium.launch()
        page=browser.new_page()
        errors=[]
        page.on('pageerror',lambda e: errors.append(str(e)))
        page.on('response',lambda r: errors.append(r.url) if r.status>=400 else None)
        base='http://127.0.0.1:'+str(server.server_port)
        page.goto(base)
        page.wait_for_selector('#workspace .hero',timeout=8000)
        links=page.locator('#nav a').evaluate_all('(all)=>all.map(a=>a.hash)')
        assert len(links)==18
        for link in links:
            page.goto(base+'/'+link)
            page.wait_for_function("h=>document.querySelector('#nav a.active')?.hash===h && document.querySelector('#workspace')?.innerText.length>0",arg=link,timeout=5000)
            for width in [390,1366]:
                page.set_viewport_size({'width':width,'height':900})
                assert page.evaluate('document.documentElement.scrollWidth-innerWidth')<2,link
        page.goto(base+'/#create')
        page.wait_for_selector('#pick-net')
        for network in ('Facebook','Instagram','TikTok','Pinterest','YouTube'):
            page.select_option('#pick-net',network)
            page.fill('#pick-search','Exemplo')
            assert page.locator('[name=target]:visible').count()==15
            page.fill('#pick-search','Exemplo 15')
            page.check('[name=target]:visible')
            assert network+'-15' in page.inner_text('#picked')
        assert page.locator('#picked [data-remove]').count()==5
        assert not page.locator('#commit, #workspace button[type=submit]').count()
        page.click('#pick-clear')
        assert not page.locator('[name=target]:checked').count()
        # teste editor
        import tempfile,subprocess,json,pathlib
        with tempfile.TemporaryDirectory() as folder:
            clip=pathlib.Path(folder)/'clip.webm'
            subprocess.run(['ffmpeg','-loglevel','error','-f','lavfi','-i','testsrc2=s=320x240:r=24','-f','lavfi','-i','sine=frequency=350','-t','4','-c:v','libvpx','-c:a','libopus',str(clip)],check=True)
            page.click('a[href="/static/studio.html"]')
            page.set_viewport_size({'width':390,'height':850})
            assert page.evaluate('document.documentElement.scrollWidth-innerWidth')<2
            page.set_input_files('#file',clip)
            page.fill('#title','Teste de exportação')
            page.click('#render')
            assert 'autorização' in page.inner_text('#status')
            page.check('#rights')
            page.fill('#start','0.5')
            page.fill('#end','3.5')
            page.click('#render')
            page.wait_for_selector('#save:visible',timeout=15000)
            with page.expect_download() as download:
                page.click('#save')
            dest=pathlib.Path(folder)/download.value.suggested_filename
            download.value.save_as(dest)
            tracks=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-of','json',str(dest)]))['streams']
            assert any(t.get('width')==1080 and t.get('height')==1920 for t in tracks),tracks
            assert any(t['codec_type']=='audio' for t in tracks),tracks
            subprocess.run(['ffmpeg','-v','error','-xerror','-i',str(dest),'-f','null','-'],check=True)
            print('Editor rápido validado',dest.suffix)
        assert not errors,errors
        browser.close()
    server.shutdown()
