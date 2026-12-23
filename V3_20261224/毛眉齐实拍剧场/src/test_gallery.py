"""Run with Playwright installed. No motor or system clipboard writes."""
import os,sys,threading,time,subprocess as sp
from playwright.sync_api import sync_playwright
import replay as g
from pathlib import Path
os.chdir(g.ROOT)
started=[]
def fake(scene):
 started.append(scene['id'])
 return sp.Popen([sys.executable,'-u','-c',"""
import time,sys
for s in ('ready','home','before','next','running','running'):
 print('CHECK',s)
 if sys.stdin.readline().strip()!='go':print('STOP !STOP');sys.exit(1)
 if s=='before':print('START '+sys.argv[1])
 time.sleep(.25)
print('END '+sys.argv[1])
print('STOP !STOP')
""",scene['id']],stdin=sp.PIPE,stdout=sp.PIPE,text=True)
g.ssh=fake
server=g.ThreadingHTTPServer(('127.0.0.1',0),g.Server)
g.HOST='127.0.0.1:'+str(server.server_port)
threading.Thread(target=server.serve_forever,daemon=True).start()
with sync_playwright() as pw:
 b=pw.chromium.launch(executable_path='/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',headless=True)
 p=b.new_page(viewport={'width':1360,'height':870})
 errs=[]
 p.on('pageerror',lambda e:errs.append(str(e)))
 p.on('response',lambda resp:errs.append(resp.url) if resp.status>=400 and 'favicon' not in resp.url else None)
 p.set_default_timeout(5500)
 p.goto((g.ROOT/'index.html').as_uri())
 p.locator('.card').first.click()
 assert not p.locator('#allow').count()
 p.locator('#exit').click()
 p.goto('http://'+g.HOST)
 p.wait_for_timeout(550)
 p.screenshot(path='/tmp/gal-main.jpg')
 print('cards',p.locator('.card').count(),p.locator('#count').inner_text())
 assert p.locator('#show').is_visible()==False
 assert not started
 assert '实拍定格' in p.locator('.card').first.inner_text()
 assert '旧录像' not in p.locator('.card').first.inner_text()
 p.locator('.card').first.click()
 assert p.locator('#show img').get_attribute('src')=='share/cardC001.png'
 assert '摆这个表情' in p.locator('[data-robot]').inner_text()
 assert '复制对照图' in p.locator('#copy').inner_text()
 p.screenshot(path='/tmp/gal-panda.jpg')
 p.locator('#allow').check()
 p.locator('[data-robot]').click()
 p.wait_for_function("document.querySelector('#msg').textContent.includes('已回正并断开')")
 p.locator('#allow').uncheck()
 p.locator('#exit').click()
 p.get_by_role('button',name='熊猫头',exact=True).click()
 assert p.locator('.card').count()>=10
 assert p.locator('.card img[src$=".gif"]').count()==0
 p.get_by_role('button',name='视频模仿',exact=True).click()
 assert '14 个表情' in p.locator('#count').inner_text()
 p.locator('.card').first.click()
 assert p.locator('#show img').get_attribute('src')=='share/B502.gif'
 p.locator('#exit').click()
 p.get_by_role('button',name='全部',exact=True).click()
 p.locator('#q').fill('B101')
 p.locator('.card').first.click()
 if not p.locator('#allow').count():raise RuntimeError(errs)
 assert p.locator('[data-robot=B101]').is_disabled()
 assert p.locator('#show img').count()==1
 p.screenshot(path='/tmp/gal-dialog.jpg')
 p.locator('#allow').check()
 p.locator('[data-robot=B101X]').click()
 p.wait_for_function("document.querySelector('#msg').textContent.includes('已回正并断开')")
 p.locator('[data-robot=B101]').click()
 p.wait_for_function("document.querySelector('#msg').textContent.includes('正在回正')")
 p.keyboard.press('Escape')
 p.wait_for_function("document.querySelector('#msg').textContent.includes('已停止')")
 assert started==['C001','B101X','B101']
 p.locator('#exit').click()
 p.locator('#q').fill('R021')
 p.locator('.card').first.click()
 assert p.locator('#show img').get_attribute('src')=='share/R021.gif'
 p.locator('#exit').click()
 p.locator('#q').fill('周星驰')
 p.set_viewport_size({'width':390,'height':844})
 p.locator('.card').first.click()
 p.wait_for_timeout(300);p.screenshot(path='/tmp/gal-mobile.jpg')
 print('errors',errs[:5]);assert not errs
 b.close()
server.shutdown()
