"""本机浏览器来源校验。仅构造 HTTP 请求头，不连接驱动。"""
import unittest
from http.client import HTTPMessage
from types import SimpleNamespace
from stage import Panel

class PanelOriginTest(unittest.TestCase):
    def allowed(self, origin='http://127.0.0.1', ref='http://127.0.0.1:8776/',
                site='same-origin', host='127.0.0.1:8776', tag='1', mime='application/json',
                duplicate=False):
        panel=Panel.__new__(Panel)
        panel.server=SimpleNamespace(server_port=8776)
        panel.headers=HTTPMessage()
        for name,value in [('Host',host),('Origin',origin),('Sec-Fetch-Site',site),
                           ('Referer',ref),('Content-Type',mime),('X-Bear',tag)]:
            if value is not None:
                panel.headers[name]=value
        if duplicate:
            panel.headers['Origin']='http://127.0.0.1:8776'
        return panel.allowed(post=True)

    def test_chrome(self):
        self.assertTrue(self.allowed())

    def test_standard(self):
        self.assertTrue(self.allowed('http://127.0.0.1:8776'))
        self.assertTrue(self.allowed('http://127.0.0.1:8776',site=None,ref=None))

    def test_reject_missing_or_mismatched_origin_evidence(self):
        for d in [dict(site=None),dict(site='same-site'),dict(site='cross-site'),
                  dict(origin='http://127.0.0.1:9000'),dict(origin='https://example.org'),
                  dict(ref='http://127.0.0.1:8776.evil/'),dict(ref='http://127.0.0.1:8777/'),
                  dict(host='127.0.0.1'),dict(ref=None),dict(origin='null'),dict(origin=None),
                  dict(duplicate=True),dict(tag=None),dict(mime='text/plain'),
                  dict(origin='http://127.0.0.1:8776',site='cross-site')]:
            with self.subTest(d=d):
                self.assertFalse(self.allowed(**d))

if __name__=='__main__':
    unittest.main()
