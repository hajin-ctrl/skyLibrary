"""Exact in-memory BM25 over eligible corpus, dense rank, RRF, lexical coverage rerank."""
from collections import Counter
from math import log,isfinite
import re,unicodedata

MAX_CORPUS=10000
RANK_VERSION='bm25-rrf-coverage-v1'
def terms(text):
    # Korean eojeol + syllable bigrams; not a morphological analyzer.
    out=[]
    for w in re.findall(r'[가-힣]+|[a-z0-9]+',unicodedata.normalize('NFC',text).lower()):
        out.append(w)
        if re.fullmatch('[가-힣]+',w) and len(w)>1: out.extend('~'+w[i:i+2] for i in range(len(w)-1))
    return out

def rank(query,rows,k=5):
    if not 1<=k<=5 or len(rows)>MAX_CORPUS: raise ValueError('ranking bounds')
    if not rows: return []
    q=set(terms(query)); docs={str(r['chunk_id']):Counter(terms(r['body'])) for r in rows}
    if len(docs)!=len(rows) or any(not isfinite(float(r['distance'])) or not -1e-6<=float(r['distance'])<=2.000001 for r in rows): raise ValueError('invalid candidates')
    by_id={str(r['chunk_id']):r for r in rows}; n=len(rows); avg=max(1,sum(sum(c.values()) for c in docs.values())/n)
    idf={t:log(1+(n-sum(t in c for c in docs.values())+0.5)/(sum(t in c for c in docs.values())+0.5)) for t in q}
    scores={i:sum(idf[t]*c[t]*2.2/(c[t]+1.2*(0.25+0.75*sum(c.values())/avg)) for t in q if c[t]) for i,c in docs.items()}
    # Exclude dense candidates with nonpositive cosine similarity; empirical threshold needs evaluation.
    dense=sorted((i for i in docs if float(by_id[i]['distance'])<1),key=lambda i:(float(by_id[i]['distance']),i))[:20]
    sparse=sorted((i for i in docs if scores[i]>0),key=lambda i:(-scores[i],i))[:20]
    fused={i:0.0 for i in set(dense+sparse)}
    for order in (dense,sparse):
        for j,i in enumerate(order,1): fused[i]+=1/(60+j)
    order=sorted(fused,key=lambda i:(-(fused[i]+0.005*len(q&docs[i].keys())/max(1,len(q))),i))
    return [by_id[i] for i in order[:k]]
