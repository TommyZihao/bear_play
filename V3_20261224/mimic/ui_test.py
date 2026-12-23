import os,sys
from playwright.sync_api import sync_playwright
with sync_playwright() as pw:
 b=pw.chromium.launch(executable_path='/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',headless=True)
 p=b.new_page(viewport={'width':1360,'height':850})
 errs=[]
 p.on('pageerror',lambda e:errs.append(str(e)))
 p.set_default_timeout(6500)
 p.goto(sys.argv[1]);p.wait_for_function("()=>state.pose")
 print('initial',p.locator('#line').text_content(),p.locator('#live').is_disabled())
 p.screenshot(path=os.environ['B']+'/work/mimic.jpg')
 assert p.locator('.meter').count()==11
 if len(sys.argv)>2:
  mode=sys.argv[2]
  p.locator('#start').click()
  if mode=='locked':
   p.wait_for_function("()=>state.line.includes('实拍站')")
   assert not p.evaluate('state.opened')
  if mode=='camera':
   p.wait_for_function("()=>state.camera",timeout=14000)
   p.wait_for_timeout(3100)
   print('frame',p.evaluate('state.frame'),p.evaluate('state.fps'),p.evaluate('state.latency'),p.evaluate('state.line'))
   assert p.evaluate('state.frame>15 && !state.active')
   p.locator('#close').click()
  if mode=='mock':
   p.wait_for_function("()=>state.face")
   p.locator('#cal').click()
   p.wait_for_function("()=>state.ready")
   # Fresh calibration should start once without a second click.
   p.wait_for_function("()=>state.robot==='实机跟随'")
   p.keyboard.press('Escape')
   p.wait_for_function("()=>!state.active")
   print('esc',p.evaluate('state.robot'))
   p.locator('#close').click()
 p.set_viewport_size({'width':390,'height':810});p.wait_for_timeout(380)
 print('mobile width',p.evaluate('document.body.scrollWidth'),'errors',errs)
 assert not errs and p.evaluate('document.body.scrollWidth')<=390
 b.close()
