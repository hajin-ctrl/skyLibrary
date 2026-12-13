import json
from pathlib import Path
from fastapi.testclient import TestClient
from backend.app.main import app
from backend.app.api import app_router as mobile
from backend.app.core.config import Settings
from backend.contracts.routes import ROUTES


def test_mobile_default_policy(monkeypatch):
    monkeypatch.setattr(mobile,'get_settings',lambda:Settings(_env_file=None))
    with TestClient(app) as client:
        r=client.get('/api/v1/app/config');assert r.status_code==200,r.text
        d=r.json()['data'];assert d['maintenance'] and not any(d[k] for k in ['registration_enabled','personal_records_enabled','ai_enabled','history_enabled','notification_enabled','emergency_online_enabled'])
        assert client.get('/api/v1/app/version').status_code==404
        assert client.post('/api/v1/content/reports',json={'version_id':'00000000-0000-4000-8000-000000000001','reason_code':'other'}).status_code==403


def test_mobile_contract_catalog():
    catalog=json.loads(Path('android/app/src/main/assets/task15_routes.json').read_text())
    assert len(catalog)==135
    assert {(c['method'],c['path'],c['operation']) for c in catalog}=={(r.method,r.path.lstrip('/'),r.operation_id) for r in ROUTES}
    current={r.operation_id for r in app.routes if getattr(r,'operation_id',None)}
    assert len(current)==135
    assert {r.operation_id for r in ROUTES}==current
