"""Synthetic metadata and policy regression; not a real APK or approval."""
from datetime import datetime,timezone,timedelta
from contextlib import contextmanager
from uuid import uuid4
import pytest
from sqlalchemy import create_engine, MetaData, Table, Column, Integer, Text, LargeBinary, DateTime, select, insert, update
from sqlalchemy.orm import Session
from backend.app.services import release
from backend.app.core.errors import ServiceError
from backend.app.api import app_router as ar
from backend.app.core.config import Settings
from backend.contracts import models as d
from backend.tests.test_task07_auth import AwareSQLite
from scripts.verify_task19_apk import validate_outputs, verify, VerificationError

@pytest.fixture
def versions(monkeypatch):
    engine=create_engine('sqlite://');m=MetaData();v=Table('app_versions',m,Column('version_code',Integer,primary_key=True),Column('version_name',Text),Column('min_supported_code',Integer),Column('download_url',Text),Column('sha256',LargeBinary),Column('status',Text),Column('released_at',AwareSQLite()));m.create_all(engine);monkeypatch.setattr(release,'V',v)
    now=datetime.now(timezone.utc)
    with engine.begin() as conn:
        for n in (17,18): conn.execute(insert(v).values(version_code=n,version_name=f'0.0.{n}-dev',min_supported_code=15,download_url=f'https://stage.example.invalid/private-debug/{n}.apk',sha256=b'x'*32,status='released',released_at=now))
    yield engine,v
    engine.dispose()

@pytest.mark.parametrize('state',['withdrawn','future','missing_date'])
def test_latest_release_fails_closed(versions,state):
    engine,v=versions
    with Session(engine) as s:
        assert release.latest(s)[0].version_code==18
        vals={'status':'withdrawn'} if state=='withdrawn' else {'released_at':datetime.now(timezone.utc)+timedelta(days=1) if state=='future' else None}
        s.execute(update(v).where(v.c.version_code==18).values(**vals))
        with pytest.raises(ServiceError):release.latest(s)

def test_metadata_rechecked_after_proof(monkeypatch):
    from fastapi.testclient import TestClient
    from backend.app.main import app
    now=datetime.now(timezone.utc)
    p=d.AppVersionIn(version_code=17,version_name='0.0.17-dev',min_supported_code=15,download_url='https://stage.example.invalid/private-debug/17.apk',sha256='a'*64)
    @contextmanager
    def tx():yield object()
    monkeypatch.setattr(ar,'transaction',tx);monkeypatch.setattr(ar,'get_settings',lambda:Settings(_env_file=None,enable_release_test=True));monkeypatch.setattr(release,'proof',lambda p:uuid4());monkeypatch.setattr(release,'check_approver',lambda *a:None)
    results=iter([(p,now),(p.model_copy(update={'version_code':18}),now)])
    monkeypatch.setattr(release,'latest',lambda s:next(results))
    with TestClient(app) as client:assert client.get('/api/v1/app/version').status_code==404

SIGN='Verified using v2 scheme (APK Signature Scheme v2): true\nSigner #1 certificate SHA-256 digest: '+'a'*64+'\n'
BADGE="package: name='kr.skylibrary.app' versionCode='19' versionName='1.0.0'\n"
@pytest.mark.parametrize('mutation',['debug','wrong_package','wrong_cert','no_v2','extra_signer','call_permission'])
def test_offline_parser_rejects_invalid(mutation):
    sign,badge=SIGN,BADGE
    if mutation=='debug':badge+='application-debuggable\n'
    elif mutation=='wrong_package':badge=badge.replace('kr.skylibrary.app','kr.skylibrary.app.dev')
    elif mutation=='wrong_cert':sign=sign.replace('a'*64,'b'*64)
    elif mutation=='no_v2':sign=sign.replace(': true',': false')
    elif mutation=='extra_signer':sign+='Signer #2 certificate SHA-256 digest: '+'b'*64+'\n'
    else:badge+="uses-permission: name='android.permission.CALL_PHONE'\n"
    with pytest.raises(VerificationError):validate_outputs(sign,badge,19,'1.0.0','a'*64)

def test_offline_parser_expected_and_missing_file(tmp_path):
    validate_outputs(SIGN,BADGE,19,'1.0.0','a'*64)
    with pytest.raises(VerificationError):verify(tmp_path/'missing.apk',expected_sha='a'*64,cert='a'*64,code=19,name='1.0.0')
