"""Ollama local BGE-M3 adapter; fail closed on digest, count and vector mismatch."""
import math,re,struct
from hashlib import sha256
from dataclasses import dataclass
from urllib.parse import urlsplit
import httpx

DIM=1024
MODEL='bge-m3:latest'
class RagUnavailable(RuntimeError): pass

def vector(values):
    if not isinstance(values,(list,tuple)) or len(values)!=DIM or any(type(x) not in (int,float) or not math.isfinite(x) or abs(x)>1e20 for x in values) or not any(values):
        raise RagUnavailable('invalid embedding')
    return [float(x) for x in values]

def vector_digest(values):
    """Canonical big-endian float32, matching pgvector storage precision."""
    return sha256(struct.pack(f'!{DIM}f',*vector(values))).hexdigest()

def normalized_digest(value):
    if not isinstance(value,str) or not re.fullmatch(r'(?:sha256:)?[a-f0-9]{64}',value): raise RagUnavailable('invalid model digest')
    return value.removeprefix('sha256:')

@dataclass(frozen=True)
class Embedded:
    values: list[float]
    token_count: int

class OllamaEmbedding:
    def __init__(self,base_url,expected_digest,*,transport=None):
        p=urlsplit(base_url)
        if p.scheme!='http' or p.hostname not in ('localhost','127.0.0.1','::1','ollama') or p.username or p.password or p.path not in ('','/') or p.query or p.fragment or p.port not in (None,11434): raise RagUnavailable('local Ollama endpoint required')
        self.digest=normalized_digest(expected_digest)
        self.client=httpx.Client(base_url=base_url,timeout=httpx.Timeout(60,connect=3),follow_redirects=False,trust_env=False,transport=transport)
    def __enter__(self): return self
    def __exit__(self,*args): self.client.close()
    def _json(self,method,path,**kwargs):
        try:
            r=self.client.request(method,path,**kwargs); r.raise_for_status(); data=r.json()
            if not isinstance(data,dict): raise ValueError()
            return data
        except (httpx.HTTPError,ValueError): raise RagUnavailable('Ollama request failed') from None
    def verify(self):
        tags=self._json('GET','/api/tags').get('models',[])
        if not isinstance(tags,list): raise RagUnavailable('invalid model registry')
        matches=[x for x in tags if isinstance(x,dict) and x.get('name',x.get('model')) in ('bge-m3',MODEL)]
        if len(matches)!=1 or normalized_digest(matches[0].get('digest'))!=self.digest: raise RagUnavailable('model digest mismatch')
    def embed(self,text):
        if not isinstance(text,str) or not text.strip() or len(text.encode('utf8'))>12000: raise RagUnavailable('invalid embedding text')
        self.verify()
        r=self._json('POST','/api/embed',json={'model':MODEL,'input':text,'truncate':False})
        if r.get('model') not in ('bge-m3',MODEL) or not isinstance(r.get('embeddings'),list) or len(r['embeddings'])!=1: raise RagUnavailable('unexpected embedding response')
        n=r.get('prompt_eval_count')
        if type(n) is not int or not 1<=n<=8192: raise RagUnavailable('missing/invalid token count')
        out=Embedded(vector(r['embeddings'][0]),n)
        self.verify()
        return out
