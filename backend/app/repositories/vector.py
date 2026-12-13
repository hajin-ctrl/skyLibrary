"""Internal exact cosine retrieval foundation, not the TASK-10 public RAG service."""
from math import isfinite
from sqlalchemy import text,bindparam
from backend.app.models.vector import Vector, VECTOR_DRIVER_AVAILABLE

class VectorRepository:
    def __init__(self, session): self.session=session
    @staticmethod
    def statement():
        return text('''SELECT chunk_id, embedding_id, body, locator, document_version_id,
            embedding <=> CAST(:query AS vector) AS distance
            FROM skylibrary.public_rag_candidates
            WHERE index_id=:index_id
            ORDER BY distance, chunk_id LIMIT :limit''').bindparams(bindparam('query',type_=Vector(1024)))
    def nearest(self,index_id,query,limit=5):
        if len(query)!=1024 or any(not isfinite(x) for x in query) or not any(x!=0 for x in query):
            raise ValueError('invalid 1024-dimensional query vector')
        if not 1<=limit<=100: raise ValueError('invalid limit')
        if not VECTOR_DRIVER_AVAILABLE: raise RuntimeError('pgvector is required')
        return self.session.execute(self.statement(),{'index_id':index_id,'query':query,'limit':limit}).mappings().all()
