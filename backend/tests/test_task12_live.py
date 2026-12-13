"""All provider payloads here are synthetic; no network or real coordinates from users."""
from datetime import timedelta
from hashlib import sha256
import json
import httpx
import pytest
from fastapi.testclient import TestClient
from backend.app.core.config import Settings
from backend.app.core.errors import ServiceError
from backend.app.integrations.providers import (HTTP,Unavailable,NOW,SPECS,aed_row,air_row,alert_row,disaster_row,rss_rows,point,distance,xml,source)
from backend.app.integrations.store import classify,unavailable
from backend.app.integrations.mapping import Mapping,RegionMap,load_mapping
from backend.app.integrations.service import LiveService,render_live
from backend.app.integrations.refresh import import_civil,unique,refresh
from backend.contracts import models as d

# Invented fixtures only. Not distributed as a runtime catalog.
A={'org':'fixture AED','buildAddress':'fixture region street','wgs84Lat':'37.0','wgs84Lon':'127.0','buildPlace':'fixture room'}
def mapping():return Mapping(reviewed_by='fixture',official_source='fixture',regions=[RegionMap(code='12345',name='fixture region',address_prefixes=['fixture region'],disaster_names=['fixture region'],air_district='fixture district',air_zone='fixture zone',station_name='fixture station',station_address='fixture address')])
def cfg(**kw):return Settings(_env_file=None,enable_integrations_test=True,**kw)
def meta(kind,at=None,state='ok',rows=None):
    at=at or NOW();return classify(kind,{'fetched_at':at,'expires_at':at+timedelta(seconds=SPECS[kind][4]),'payload':{'rows':rows if rows is not None else []},'integration_state':state},NOW())
class Store:
    def __init__(self,rows=None):self.rows=rows or {};self.saved={};self.failures=[]
    def load(self,k,scope='global'):return self.rows.get((k,scope),(None,unavailable()))
    def save(self,k,scope,rows,at):self.saved[k,scope]=(rows,at)
    def failed(self,k,scope):self.failures.append((k,scope))
class Budget:
    def __init__(self):self.calls=[]
    def __call__(self,k):self.calls.append(k)
    def lock(self,k):
        from contextlib import nullcontext
        return nullcontext()

def test_aed_xml_pagination():
    calls=[]
    def handler(r):
        calls.append(r);p=int(r.url.params['pageNo']);assert r.url.params['ServiceKey']=='fixture-key'
        return httpx.Response(200,content=f'<response><header><resultCode>00</resultCode></header><body><totalCount>2</totalCount><pageNo>{p}</pageNo><items><item><org>fixture {p}</org></item></items></body></response>'.encode())
    b=Budget();items=HTTP(b,httpx.MockTransport(handler)).pages('aed','fixture-key',{},size=1,cap=2)
    assert [x['org'] for x in items]==['fixture 1','fixture 2'] and len(b.calls)==2

def test_pagination_reject_repeat_and_incomplete():
    def handler(r):return httpx.Response(200,json={'header':{'resultCode':'00'},'body':{'totalCount':2,'pageNo':int(r.url.params['pageNo']),'items':[{'fixture':1}]}})
    with pytest.raises(Unavailable):HTTP(Budget(),httpx.MockTransport(handler)).pages('air','fixture',{},size=1,cap=2)
    with pytest.raises(Unavailable):HTTP(Budget(),httpx.MockTransport(handler)).pages('air','fixture',{},size=1,cap=1)

@pytest.mark.parametrize('status',[302,401,429])
def test_no_retry_on_redirect_auth_quota(status):
    b=Budget();h=HTTP(b,httpx.MockTransport(lambda r:httpx.Response(status,headers={'Location':'https://example.invalid/'})))
    with pytest.raises(Unavailable):h.get('air',{})
    assert b.calls==['air']

def test_retry_5xx():
    b=Budget();h=HTTP(b,httpx.MockTransport(lambda r:httpx.Response(503 if len(b.calls)==1 else 200,content=b'ok')))
    assert h.get('air',{})==b'ok' and len(b.calls)==2

def test_xml_dtd_blocked():
    with pytest.raises(Unavailable):xml(b'<!DOCTYPE a [<!ENTITY x "fixture">]><a>&x;</a>')

def test_distance_and_dedup():
    a=aed_row(A,NOW());assert a.availability=='unknown' and a.manager_name is None and a.opening_hours is None
    assert distance(a.coordinates,point(37,127))==0 and 1100<distance(point(37,127),point(37.01,127))<1120
    assert len(unique([a,a]))==1
    with pytest.raises(Unavailable):unique([a,a.model_copy(update={'name':'conflict'})])
    with pytest.raises(Unavailable):point(0,0)

def test_fresh_stale_unavailable():
    rows,m=meta('disaster');assert rows==[] and m.freshness=='fresh'
    rows,m=meta('disaster',state='degraded');assert rows is None and m.freshness=='unavailable'
    rows,m=meta('disaster',state='degraded',rows=[{'test':1}]);assert m.freshness=='stale'
    rows,m=meta('disaster',at=NOW()-timedelta(seconds=901),rows=[{'test':1}]);assert rows is None and m.freshness=='unavailable'

def test_mapping_hash_and_hierarchy(tmp_path):
    p=tmp_path/'map.json';p.write_text(mapping().model_dump_json());c=cfg(live_mapping_path=str(p),live_mapping_sha256=sha256(p.read_bytes()).hexdigest());assert load_mapping(c).regions[0].code=='12345'
    p.write_text('{}')
    with pytest.raises(Unavailable):load_mapping(c)
    with pytest.raises(ValueError):Mapping(reviewed_by='fixture',official_source='fixture',regions=[RegionMap(code='12345',name='fixture',parent_code='12345',address_prefixes=['fixture'])])

def test_facility_consent_and_manual():
    a=aed_row(A,NOW());store=Store({('aed','global'):meta('aed',rows=[a.model_dump(mode='json')])});s=LiveService(store,mapping(),cfg());q=d.LocationSearch(coordinates=point(37,127))
    with pytest.raises(ServiceError) as e:s.facilities(q,'aed')
    assert e.value.status==403
    r=s.facilities(q,'aed',consent=True);assert len(r.items)==1 and r.items[0].distance_m==0
    assert s.facilities(d.LocationSearch(region_code='12345'),'aed').items[0].distance_m is None
    assert store.saved=={} and s.facilities(d.LocationSearch(region_code='12345'),'shelter').status.freshness=='unavailable'

def test_geocoder_requires_two_consents():
    s=LiveService(Store(),mapping(),cfg(live_reviewed_providers='map',enable_external_geocoder_test=True,map_server_api_key='fixture-key'));b=Budget()
    def handler(r):
        assert r.headers['Authorization']=='KakaoAK fixture-key';return httpx.Response(200,json={'documents':[{'region_type':'H','code':'12345'}]})
    http=HTTP(b,httpx.MockTransport(handler))
    with pytest.raises(ServiceError):s.resolve(point(37,127),consent=True,http=http)
    assert not b.calls
    assert s.resolve(point(37,127),consent=True,third_party=True,http=http).code=='12345' and b.calls==['map']

def test_air_and_warning_independent():
    at=NOW();r=mapping().regions[0];row=air_row({'pm10Value':'20','pm10Grade1h':'1','pm25Value':'-','pm25Flag':'점검','dataTime':at.isoformat()},r,at)
    assert row.station_name=='fixture station' and row.pm25 is None and row.pm25_grade is None
    st=Store({('air',str(r.id)):meta('air',rows=[row.model_dump(mode='json')])});s=LiveService(st,mapping(),cfg());out=s.air(d.AirQuery(region_code=r.code));assert out.measurement.pm10==20 and out.alerts is None and out.alert_status.freshness=='unavailable'
    assert '없다는 뜻 아님' in render_live(out,0).answer
    with pytest.raises(Unavailable):air_row({'pm10Value':'nan','dataTime':at.isoformat()},r,at)

def test_alert_and_disaster_exact_match():
    at=NOW();t=at.strftime('%Y-%m-%d');clock=at.strftime('%H:%M');a=alert_row({'issueDate':t,'issueTime':clock,'sn':'1','itemCode':'PM10','moveName':'fixture zone','issueGbn':'주의보'},at,'UNMAPPED')
    # Use explicit UTC timestamp for disaster fixture.
    v=disaster_row({'SN':'1','DST_SE_NM':'fixture','MSG_CN':'fixture message','CRT_DT':at.isoformat()},at,'UNMAPPED')
    st=Store({('disaster','global'):meta('disaster',rows=[{'record':v.model_dump(mode='json'),'names':'fixture region2'}]),('alert','global'):meta('alert',rows=[{'record':a.model_dump(mode='json'),'district':'fixture district','zone':'fixture zone'}])})
    s=LiveService(st,mapping(),cfg());assert s.disasters(d.LiveQuery(region_code='12345')).items==[]
    out=s.air(d.AirQuery(region_code='12345'));assert len(out.alerts)==1 and out.measurement is None

def test_rss_metadata_only():
    from email.utils import format_datetime
    at=NOW();raw=f'<rss><channel><item><title>감염병 fixture</title><link>https://www.kdca.go.kr/fixture</link><pubDate>{format_datetime(at)}</pubDate><description>private fixture body</description></item></channel></rss>'.encode()
    r=rss_rows(raw,at);assert len(r)==1 and 'private fixture body' not in r[0].model_dump_json()
    with pytest.raises(Unavailable):rss_rows(raw.replace(b'www.kdca.go.kr',b'example.invalid'),at)

def test_civil_import_fail_closed(tmp_path):
    p=tmp_path/'f.csv';p.write_text('id,name,address,latitude,longitude,status\n1,fixture,fixture region,37,127,active\n2,fixture inactive,fixture region,37,127,inactive\n');m=tmp_path/'m.json';data={'source_url':'https://www.data.go.kr/data/15021098/standard.do','sha256':sha256(p.read_bytes()).hexdigest(),'encoding':'utf-8-sig','columns':{x:x for x in ['id','name','address','latitude','longitude','status']},'crs':'EPSG:4326','reviewed_by':'fixture','snapshot_at':NOW().isoformat(),'complete_snapshot':True,'active_status_values':['active'],'inactive_status_values':['inactive']};m.write_text(json.dumps(data));st=Store();assert import_civil(p,m,st,cfg(live_reviewed_providers='civil'))==1
    assert len(st.saved['civil','global'][0])==1
    data['active_status_values']=['unknown'];m.write_text(json.dumps(data))
    with pytest.raises(Unavailable):import_civil(p,m,Store(),cfg(live_reviewed_providers='civil'))

def test_refresh_error_not_overwrite():
    st=Store();c=cfg(enable_live_refresh=True,live_reviewed_providers='aed',aed_api_key='fixture');b=Budget();http=HTTP(b,httpx.MockTransport(lambda r:httpx.Response(429)))
    with pytest.raises(Unavailable):refresh('aed',c,st,b,http)
    assert st.failures==[('aed','global')] and not st.saved

def test_default_gate_and_enabled_unavailable(monkeypatch):
    from backend.app.main import app
    from backend.app.api import live_router as module
    from backend.app.core import config
    monkeypatch.setattr(module,'get_settings',lambda:Settings(_env_file=None))
    with TestClient(app) as client:
        assert client.get('/api/v1/locations/aed?region_code=12345').status_code==403
        assert client.get('/api/v1/health').status_code==200
        monkeypatch.setattr(module,'get_settings',lambda:cfg())
        monkeypatch.setattr(module,'LiveService',lambda:LiveService(Store(),mapping(),cfg()))
        response=client.get('/api/v1/locations/aed?region_code=12345');assert response.status_code==200,response.text
        assert response.json()['data']['items'] is None and response.json()['data']['status']['freshness']=='unavailable'
        assert response.headers['Cache-Control']=='no-store'
        assert client.get('/api/v1/disasters?unknown=1').status_code==422
        assert client.post('/api/v1/locations/aed/search',json={'coordinates':{'latitude':37.,'longitude':127.}}).status_code==403

def test_function_calling_live_cached_adapter():
    from backend.app.agent.tools import Dispatcher,handlers
    a=aed_row(A,NOW());s=LiveService(Store({('aed','global'):meta('aed',rows=[a.model_dump(mode='json')])}),mapping(),cfg());dispatch=Dispatcher(handlers(None,live=s),mode='live',authorized=True)
    r=dispatch.call('find_nearby_aed',{'region_code':'12345'});assert len(r.items)==1 and r.items[0].distance_m is None
    assert '이번 조회 결과 1건' in render_live(r,0).answer

def test_cache_sql_is_scoped_and_compiles():
    from contextlib import contextmanager
    from sqlalchemy.dialects import postgresql
    from backend.app.integrations.store import SnapshotStore,_key
    seen=[]
    class Session:
        def execute(self,q):seen.append(q.compile(dialect=postgresql.dialect()))
    @contextmanager
    def tx():yield Session()
    s=SnapshotStore(tx=tx);s.save('aed','global',[],NOW());s.failed('aed','global');s.purge()
    assert len(seen)==4 and 'ON CONFLICT' in str(seen[0]) and 'ON CONFLICT' in str(seen[1])
    with pytest.raises(ValueError):_key('aed','37,127')

def test_refresh_air_station_name_and_address(tmp_path):
    m=tmp_path/'map.json';m.write_text(mapping().model_dump_json());c=cfg(enable_live_refresh=True,live_reviewed_providers='air,stations',airkorea_api_key='fixture',airkorea_station_api_key='fixture',live_mapping_path=str(m),live_mapping_sha256=sha256(m.read_bytes()).hexdigest());st=Store();calls=[]
    class Mock:
        def pages(self,kind,*a,**kw):
            calls.append(kind)
            if kind=='stations':return [{'stationName':'fixture station','addr':'fixture address'}]
            return [{'dataTime':NOW().isoformat(),'pm10Value':'20','pm10Grade1h':'1'}]
    result=refresh('air',c,st,Budget(),Mock());assert result['success_scopes']==1 and calls==['stations','air']
    assert len(st.saved)==1

def test_no_raw_coordinate_pair_in_general_agent():
    from backend.app.agent.graph import route
    assert route('미세먼지 37.12345,127.12345')=='abstain'
