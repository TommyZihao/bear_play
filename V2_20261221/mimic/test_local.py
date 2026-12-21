import app,unittest,json,http.client,threading
from unittest.mock import patch
class Local(unittest.TestCase):
 def test_same_origin(self):
  with patch.object(app,'studio',app.Studio()),app.ThreadingHTTPServer(('127.0.0.1',0),app.UI) as server:
   server.addr='127.0.0.1:'+str(server.server_port)
   app.background(server.serve_forever)
   base='http://'+server.addr
   def post(origin,key,site,ref):
    conn=http.client.HTTPConnection(server.addr,timeout=2)
    try:
     conn.request('POST','/act',json.dumps({'op':'beat','tab':'test'}),{'Origin':origin,'Sec-Fetch-Site':site,'Referer':ref,'X-Studio':key})
     r=conn.getresponse();r.read()
     return r.status
    finally:conn.close()
   try:
    for origin in ('null',base):
     self.assertEqual(post(origin,app.TOKEN,'same-origin',base+'/'),200)
     self.assertEqual(post(origin,'stale','same-origin',base+'/'),401)
     self.assertEqual(post(origin,app.TOKEN,'cross-site',base+'/'),403)
    self.assertEqual(post('null',app.TOKEN,'same-origin','http://localhost.invalid/'),403)
    self.assertEqual(post('https://example.com',app.TOKEN,'cross-site','https://example.com/'),403)
   finally:server.shutdown()
