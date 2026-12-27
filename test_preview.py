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
        assert not errors,errors
        browser.close()
    server.shutdown()
