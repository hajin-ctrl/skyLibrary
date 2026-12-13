from uuid import UUID
from fastapi.testclient import TestClient
from backend.app.main import app
from backend.app.core.config import Settings
from backend.app.core.db import Base
from backend.contracts.models import ErrorResponse
import pytest

def test_health():
    with TestClient(app) as client:
        r=client.get('/api/v1/health')
        assert r.status_code==200
        assert r.json()['data']=={'status':'ok'}
        assert str(UUID(r.headers['X-Request-ID']))==r.json()['meta']['request_id']
        assert r.headers['Cache-Control']=='no-store'

def test_ready_is_not_ready():
    with TestClient(app) as client:
        r=client.get('/api/v1/ready')
        assert r.status_code==503
        assert ErrorResponse.model_validate_json(r.content).error.code=='UPSTREAM_UNAVAILABLE'

def test_no_public_features():
    with TestClient(app) as client:
        for url in ['/docs','/openapi.json']:
            assert client.get(url).status_code==404
        assert client.get('/api/v1/education/videos').status_code==403
        assert client.post('/api/v1/auth/register',json={}).status_code==403

def test_unsafe_settings_rejected():
    for opts in [{'app_env':'production'},{'enable_ai_chat':True},{'enable_account_registration':True},{'enable_public_content':True},{'enable_content_schedule':True}]:
        with pytest.raises(RuntimeError): Settings(_env_file=None,**opts).assert_development()

def test_orm_business_models():
    from backend.app.models import TABLES
    assert len(TABLES)==len(Base.metadata.tables)==79
