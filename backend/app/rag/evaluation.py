"""Private retrieval metrics. No automatic release approval."""
from uuid import UUID,uuid4
from sqlalchemy import insert
from backend.app.content.pipeline import digest
from backend.app.models.schema import TABLES as T
from .ranking import rank
from .embedding import normalized_digest,RagUnavailable
from .store import RagStore

def metrics(cases,retrieve):
    if not cases or len(cases)>1000: raise ValueError('invalid evaluation set size')
    hits=recall=precision=mrr=0.; seen=set()
    for c in cases:
        if not isinstance(c['query'],str) or not c['query'].strip() or len(c['query'])>2000 or c['grade'] not in ('E12','E34','E56','M','H'): raise ValueError('invalid evaluation case')
        key=(c['query'].strip(),c['grade'],c.get('category_id'))
        if key in seen: raise ValueError('duplicate evaluation query')
        seen.add(key)
        expected={str(UUID(x)) for x in c['expected_document_versions']}
        if not expected: raise ValueError('missing gold label')
        result=[str(UUID(str(x))) for x in retrieve(c)][:5]; matched=set(result)&expected
        hits+=bool(matched); recall+=len(matched)/len(expected); precision+=len(matched)/5
        mrr+=next((1/i for i,x in enumerate(result,1) if x in expected),0)
    n=len(cases)
    return {'hit_at_5':hits/n,'recall_at_5':recall/n,'precision_at_5':precision/n,'mrr_at_5':mrr/n,'case_count':n}

def evaluate_staging(s,index_id,embedder,dataset):
    store=RagStore(s); release=store.release(index_id,public=False)
    if release is None or normalized_digest(release['model_digest'])!=embedder.digest: raise RagUnavailable('staging model unavailable')
    cases=dataset['cases']
    if dataset.get('kind') not in ('synthetic','reviewed_candidate') or not str(dataset.get('review_evidence','')).strip(): raise ValueError('dataset provenance required')
    known={x['document'] for x in release['config']['manifest'].values()}
    if any(not set(c['expected_document_versions'])<=known for c in cases): raise ValueError('gold document outside index')
    def retrieve(c):
        category=UUID(c['category_id']) if c.get('category_id') else None
        rows=store.rows(release,embedder.embed(c['query']).values,c['grade'],category,public=False)
        return [r['document_version_id'] for r in rank(c['query'],rows)]
    m=metrics(cases,retrieve); m['dataset_kind']=dataset['kind']; m['release_eligible']=False
    # Even passing numerical target is diagnostic only; independent review and approval remain external.
    result='invalid' if dataset['kind']=='synthetic' else ('pass' if m['hit_at_5']>=.9 else 'fail')
    s.execute(insert(T['rag_evaluation_runs']).values(id=uuid4(),index_id=index_id,dataset_digest=digest(dataset).hex(),metrics=m,case_count=len(cases),result=result))
    return m
