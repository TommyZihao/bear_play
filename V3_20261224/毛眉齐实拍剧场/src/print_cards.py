"""Export the comparison layout to a shareable still using the browser print view."""
from freeze import ROOT,merge
from render_share import catalog
from pathlib import Path
from playwright.sync_api import sync_playwright
from html import escape
import tempfile,sys
data=[r for r in merge(catalog()) if r.get('freeze')]
def page(t):
 ref=(ROOT/t['ref']).as_uri();bear=(ROOT/'still'/(t['poseId']+'.jpg')).as_uri()
 return f"""<!doctype html><meta charset=utf-8><style>
 *{{margin:0;box-sizing:border-box}}main{{display:grid;grid-template-columns:540px 540px;background:#fff}}
 figure{{height:540px;overflow:hidden;display:grid;place-items:center}}
 img{{object-fit:contain;width:100%;height:540px}}
 figure:last-child img{{transform:scale(1.21);transform-origin:center 42%}}
 </style><main><figure><img src="{ref}" alt="原图"></figure><figure><img src="{bear}" alt="实拍"></figure></main>"""
with tempfile.TemporaryDirectory() as d,sync_playwright() as pw:
 b=pw.chromium.launch(executable_path='/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',headless=True)
 p=b.new_page(viewport={'width':1080,'height':540})
 html=Path(d)/'view.html'
 for t in data:
  k=t['id']
  if len(sys.argv)>1 and k not in sys.argv[1:]:continue
  html.write_text(page(t))
  p.goto(html.as_uri()+'?'+k)
  assert p.evaluate("Array.from(document.images).every(x=>x.naturalWidth>0)"),k
  p.screenshot(path=str(ROOT/'share'/('card'+k+'.png')))
 b.close()
