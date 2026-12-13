"""Run INSIDE the dev backend container after model pull. No user data."""
import json
import httpx
from sqlalchemy import text
from backend.app.core.db import engine, SCHEMA_REVISION
from backend.app.core.config import get_settings

def main():
    from redis import Redis
    s=get_settings(); s.assert_development()
    with engine().connect() as c:
        assert c.execute(text("SELECT '[1,0]'::vector <=> '[1,0]'::vector")).scalar_one() == 0
        assert c.execute(text('SELECT version_num FROM public.alembic_version')).scalar_one() == SCHEMA_REVISION
    with Redis.from_url(s.redis_url.get_secret_value(), socket_timeout=3) as r:
        assert r.ping()
    with httpx.Client(base_url=s.ollama_base_url, timeout=180) as c:
        reply=c.post('/api/embed', json={'model':s.embedding_model,'input':'development probe'}); reply.raise_for_status()
        assert len(reply.json()['embeddings'][0])==1024
        reply=c.post('/api/generate',json={'model':s.llm_model,'prompt':'Reply with OK.','stream':False,'options':{'num_predict':8}}); reply.raise_for_status()
        assert reply.json()['response'].strip()
    print(json.dumps({'postgres_vector':'PASS','redis':'PASS','embedding_dimension':1024,'llm_generation':'PASS'}))
if __name__=='__main__':main()
