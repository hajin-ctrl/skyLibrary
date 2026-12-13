"""Bounded local Ollama chat; never send secrets, coordinates, or tools outside allowlist."""
import json
from urllib.parse import urlsplit
import httpx
from backend.app.rag.embedding import normalized_digest

MODEL='qwen2.5:7b'
class AgentUnavailable(RuntimeError): pass
class OllamaChat:
    def __init__(self,url,digest,transport=None):
        p=urlsplit(url)
        if p.scheme!='http' or p.hostname not in ('127.0.0.1','localhost','::1','ollama') or p.username or p.password or p.path not in ('','/') or p.query or p.fragment or p.port not in (None,11434): raise AgentUnavailable('local endpoint required')
        self.digest=normalized_digest(digest)
        self.client=httpx.Client(base_url=url,transport=transport,trust_env=False,follow_redirects=False,timeout=httpx.Timeout(12,connect=2))
    def __enter__(self): return self
    def __exit__(self,*a): self.client.close()
    def request(self,method,path,**kw):
        try:
            with self.client.stream(method,path,**kw) as r:
                r.raise_for_status(); buf=bytearray()
                for part in r.iter_bytes():
                    buf.extend(part)
                    if len(buf)>131072: raise AgentUnavailable('response too large')
                data=json.loads(buf)
                if not isinstance(data,dict): raise ValueError()
                return data
        except (ValueError,httpx.HTTPError): raise AgentUnavailable('model unavailable') from None
    def verify(self):
        models=self.request('GET','/api/tags').get('models',[])
        matches=[m for m in models if isinstance(m,dict) and m.get('name',m.get('model'))==MODEL]
        if len(matches)!=1 or normalized_digest(matches[0].get('digest'))!=self.digest: raise AgentUnavailable('model digest mismatch')
    def chat(self,messages,*,tools=None,schema=None):
        self.verify()
        data={'model':MODEL,'stream':False,'messages':messages,'options':{'temperature':0,'num_predict':256,'num_ctx':4096}}
        if tools: data['tools']=tools
        if schema: data['format']=schema
        r=self.request('POST','/api/chat',json=data)
        self.verify()
        if r.get('model')!=MODEL or r.get('done') is not True or r.get('done_reason')=='length' or not isinstance(r.get('message'),dict) or r['message'].get('role')!='assistant': raise AgentUnavailable('incomplete model response')
        return r['message']
