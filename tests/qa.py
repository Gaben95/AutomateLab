import sys, threading, functools, re
from pathlib import Path
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from urllib.parse import urlsplit, unquote
from bs4 import BeautifulSoup
from playwright.sync_api import sync_playwright
root=Path(sys.argv[1] if len(sys.argv)>1 else '.').resolve(); pages=sorted(root.rglob('*.html')); assert pages
for path in pages:
    soup=BeautifulSoup(path.read_text(),'html.parser'); assert len(soup.select('h1'))==1,path
    assert soup.title and soup.select_one('meta[name=description]') and soup.select_one('link[rel=canonical]'),path
    ids=[x['id'] for x in soup.select('[id]')]; assert len(ids)==len(set(ids)),path
    for node in soup.select('a[href],link[href],script[src]'):
        u=urlsplit(node.get('href',node.get('src',''))); 
        if u.scheme or u.netloc: continue
        target=(root/unquote(u.path).lstrip('/')) if u.path.startswith('/') else (path.parent/unquote(u.path) if u.path else path)
        if target.is_dir(): target=target/'index.html'
        assert target.is_file(),(path,target)
        if u.fragment: assert BeautifulSoup(target.read_text(),'html.parser').find(id=u.fragment),(path,u.fragment)
    for i in soup.select('input[id]'): assert soup.find('label',attrs={'for':i['id']}),path
print(f'Static checks passed: {len(pages)} HTML pages, internal paths, anchors, metadata, IDs, input labels')
with sync_playwright() as p:
        browser=p.chromium.launch(executable_path='/usr/bin/chromium' if Path('/usr/bin/chromium').exists() else None,args=['--no-sandbox']); page=browser.new_page(); errors=[]; page.on('pageerror',lambda e: errors.append(str(e)))
        def load(f):
            markup=f.read_text().replace('<link rel="stylesheet" href="/assets/site.css">','<style>'+ (root/'assets/site.css').read_text()+'</style>').replace('<script src="/assets/calculator.js"></script>','<script>'+ (root/'assets/calculator.js').read_text()+'</script>')
            page.set_content(markup)
        for w in [320,390,768,1440]:
            page.set_viewport_size({'width':w,'height':900})
            for f in pages:
                url=str(f.relative_to(root)); load(f)
                assert page.evaluate('document.documentElement.scrollWidth <= innerWidth'),(w,url)
                assert page.locator('main').count()==1,url
            print(f'Viewport {w}px: {len(pages)} pages, no horizontal overflow')
        load(root/'index.html'); page.keyboard.press('Tab'); assert page.locator(':focus').get_attribute('href')=='#main'
        assert page.locator('#hours').inner_text()=='16.3 h'; assert page.locator('#value').inner_text()=='$388'
        page.locator('#tasks').fill('0'); assert page.locator('#hours').inner_text()=='-1.0 h'; assert page.locator('#value').inner_text()=='-$45'
        for invalid in ['','-1','100001','0.5']:
            page.locator('#tasks').fill(invalid); assert page.locator('#hours').inner_text()=='—',invalid
        page.locator('#tasks').fill('20'); assert page.locator('#hours').inner_text()=='16.3 h'; assert not errors,errors
        print('Calculator: default, zero, negative, empty, maximum and fractional validation; keyboard skip link; no uncaught JS errors')
        browser.close()
