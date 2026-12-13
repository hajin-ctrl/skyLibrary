"""Locator-preserving text chunks. Byte budget is a heuristic; actual model count recorded separately."""
from dataclasses import dataclass
from hashlib import sha256

@dataclass(frozen=True)
class Chunk:
    ordinal: int
    locator: str
    body: str
    body_sha256: str

def chunks(sections,*,max_bytes=1800,overlap_bytes=180):
    if not 64<=max_bytes<=2400 or not 0<=overlap_bytes<max_bytes//3: raise ValueError('chunk budget')
    if not sections or len(sections)>2000: raise ValueError('invalid sections')
    result=[]; seen=set()
    for section in sections:
        locator=section['locator']; text=section['text']
        if not isinstance(locator,str) or not 1<=len(locator)<=350 or locator in seen or not isinstance(text,str) or not text.strip() or '\x00' in text: raise ValueError('invalid section')
        seen.add(locator); start=0
        while start<len(text):
            end=start; size=0
            while end<len(text) and size+len(text[end].encode('utf8'))<=max_bytes:
                size+=len(text[end].encode('utf8')); end+=1
            if end<len(text):
                # Prefer paragraph/line/word boundaries near the end, not across sections.
                candidates=[text.rfind(sep,start+(end-start)*2//3,end) for sep in ('\n',' ','。','다.')]
                cut=max(candidates)
                if cut>=start+(end-start)*2//3: end=cut+1
            body=text[start:end]
            if body.strip():
                loc=f'{locator};chars:{start}-{end}'
                result.append(Chunk(len(result),loc,body,sha256(body.encode()).hexdigest()))
                if len(result)>10000: raise ValueError('too many chunks')
            if end==len(text): break
            nxt=end; budget=0
            while nxt>start+1 and budget+len(text[nxt-1].encode())<=overlap_bytes:
                nxt-=1; budget+=len(text[nxt].encode())
            start=nxt
    if not result: raise ValueError('no chunks')
    return result
