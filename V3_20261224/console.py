"""Local UI proxy. Speech inference runs on the Q1 RK3576."""
from stage import Panel, ThreadingHTTPServer, SCENES, NO_TEXT, speech_text
import json,http.client,sys

class Console:
    def __init__(self,live=True):
        self.live=live

    def request(self,path,payload=None):
        c=http.client.HTTPConnection('127.0.0.1',18776,timeout=8 if path in ('/recognize','/stop') else 2.4)
        try:
            c.request('POST' if payload is not None else 'GET',path,json.dumps(payload) if payload is not None else None,
                      {'Origin':'http://127.0.0.1:18776','X-Bear':'1','Content-Type':'application/json'})
            r=c.getresponse()
            data=json.loads(r.read(8192))
            if r.status!=200:raise ValueError(data.get('error','剧场请求未完成'))
            return data
        except (OSError,http.client.HTTPException) as e:
            raise ValueError('剧场连接中断') from e
        finally:c.close()
    def current(self):
        data=dict(ready=False,busy=False,voiceReady=False,run=0,strength=100)
        if self.live:
            try:data=self.request('/status')
            except (OSError,http.client.HTTPException,ValueError):
                data.update(unreachable=True,message='板端连接已断开')
        return data
    def reserve(self,**q):
        if not self.live:raise ValueError('请连接 Q1')
        return self.request('/reserve',q)
    def listening(self,id,token):
        return self.request('/listening',dict(id=id,token=token))
    def release(self,token):
        return self.request('/release',dict(token=token)) if self.live else dict(ok=True)
    def hear(self,scene,pcm,token):
        if not self.live:raise ValueError('请连接 Q1')
        return self.request('/recognize',dict(id=scene['id'],pcm=pcm,token=token))
    def play(self,id,strength,sound=True,token=None,text=NO_TEXT,expo=False):
        if not self.live or id not in SCENES:raise ValueError('当前不可连接实机')
        payload=dict(id=id,strength=strength,sound=sound,token=token)
        if expo:payload['expo']=True
        if text is not NO_TEXT:
            payload['text']=speech_text(SCENES[id],text,sound,token)
        return self.request('/play',payload)['run']
    def stop(self):
        if self.live:self.request('/stop',{})

if __name__=='__main__':
    with ThreadingHTTPServer(('127.0.0.1',8776),Panel) as server:
        server.stage=Console('--preview' not in sys.argv)
        print('http://127.0.0.1:8776/',flush=True)
        try:server.serve_forever(.25)
        except KeyboardInterrupt:pass
