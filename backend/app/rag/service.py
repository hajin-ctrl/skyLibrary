"""Future TASK-11 education tool adapter; no HTTP endpoint or free-form answer generation."""
from backend.app.core.config import get_settings
from backend.contracts.models import EducationSearch,EvidenceList,Citation
from .embedding import RagUnavailable,normalized_digest
from .ranking import rank
from .store import RagStore

class EducationRetrieval:
    def __init__(self,session,embedder): self.store=RagStore(session); self.embedder=embedder
    def search(self,request:EducationSearch,*,mode,actor_authorized,development_test=False):
        cfg=get_settings()
        if mode!='education' or actor_authorized is not True or not ((cfg.enable_ai_chat and cfg.enable_public_content) or (development_test is True and cfg.app_env=='development' and cfg.enable_ai_test and cfg.enable_auth_test)): raise RagUnavailable('education search not enabled')
        if not request.grade_code: raise ValueError('select grade first')
        release=self.store.release()
        if release is None: return EvidenceList(items=[])
        if normalized_digest(release['model_digest'])!=self.embedder.digest: raise RagUnavailable('query model mismatch')
        query=self.embedder.embed(request.query).values
        ranked=rank(request.query,self.store.rows(release,query,request.grade_code,request.category_id))
        # Repeat current publication/manifest query before returning evidence. Caller must recheck again before final response.
        current=self.store.release()
        if not current or current['id']!=release['id'] or current['config']!=release['config']: raise RagUnavailable('index changed')
        latest={r['chunk_id']:r for r in self.store.rows(current,query,request.grade_code,request.category_id)}
        return EvidenceList(items=[self.store.evidence(current,latest[r['chunk_id']]) for r in ranked if r['chunk_id'] in latest])

def validate_citations(claimed:list[Citation],evidence:EvidenceList):
    """Exact metadata comparison only. Does not prove natural-language entailment."""
    if not claimed or len(claimed)>5 or len({c.chunk_id for c in claimed})!=len(claimed): return False
    allowed={e.chunk_id:e.model_dump(exclude={'excerpt'}) for e in evidence.items}
    return all(allowed.get(c.chunk_id)==c.model_dump() for c in claimed)
