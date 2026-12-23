"""Render the gallery's printable two-column shortlist from unchanged cards."""
from freeze import ROOT,merge
from render_share import catalog
from playwright.sync_api import sync_playwright
from pathlib import Path
from html import escape
import tempfile
data={r['id']:r for r in merge(catalog())}
selection=[
 ('C001','张学友熊猫头','震惊！'),('C002','熊猫头','进入委屈模式'),
 ('C004','巨石强森','你确定？'),('C003','金馆长熊猫头','眼神暗示'),
 ('C006','张学友熊猫头','我理你？'),('C005','张学友熊猫头','满头问号'),
 ('S003','憨豆','我可没动'),('S001','周星驰','你认真的？'),
 ('C007','熊猫头','拍桌！'),('C019','岳云鹏','我的天呐'),
 ('C020','绿头鸭','事情并不简单'),('S015','王宝强','嘿！')]
parts=['''<!doctype html><meta charset="utf-8"><style>
*{box-sizing:border-box;margin:0}body{background:#f6f1e6;color:#153933;font-family:"PingFang SC",sans-serif;width:1440px}
header{background:#123d35;color:#fff9ed;padding:44px 55px;display:flex;align-items:center;justify-content:space-between}
h1{font:900 66px "Songti SC";letter-spacing:3px}header span{color:#ffdb98;font-size:26px;font-weight:600;letter-spacing:1px}
main{display:grid;grid-template-columns:1fr 1fr;gap:26px;padding:38px 44px}
article{background:white;border-radius:18px;overflow:hidden}
img{display:block;width:100%;height:auto}
section{display:flex;align-items:center;justify-content:space-between;padding:20px 23px;background:#fffefa;border-top:1px solid #eee9de}
b{font-size:29px}em{font-size:21px;color:#5b736e;font-style:normal}i{font:600 20px Menlo;color:#a35025;padding-right:15px}
footer{padding:0 46px 40px;color:#506862;display:flex;justify-content:space-between;font-size:22px}
</style><header><h1>毛眉齐 · 眉毛有戏</h1><span>左边看原图　 /　右边看小熊</span></header><main>''']
for k,a,t in selection:
 f=(ROOT/'share'/('card'+k+'.png')).as_uri()
 parts.append(f'<article><img src="{f}"><section><b><i>{k}</i>{escape(t)}</b><em>{escape(a)}</em></section></article>')
parts.append('</main><footer><span>小熊机器人　·　眉毛表情精选</span><span>摄像头实拍定格　 /　12 组</span></footer>')
with tempfile.TemporaryDirectory() as tmp,sync_playwright() as pw:
 page=Path(tmp)/'print.html';page.write_text(''.join(parts))
 b=pw.chromium.launch(executable_path='/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',headless=True)
 p=b.new_page(viewport={'width':1440,'height':800})
 p.goto(page.as_uri());assert p.evaluate("Array.from(document.images).every(x=>x.naturalWidth===1080)")
 p.screenshot(full_page=True,path=str(ROOT/'share/brows.png'))
 b.close()
