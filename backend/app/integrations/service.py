"""Public read service and typed tool adapters. Coordinates live only in the request stack."""
from datetime import timedelta
from uuid import UUID
import hashlib,json,base64
from backend.contracts import models as d
from backend.app.core.config import get_settings
from backend.app.core.errors import ServiceError
from .providers import NOW,HTTP,Unavailable,distance,point,SPECS
from .store import SnapshotStore,RedisBudget,reviewed,unavailable
from .mapping import load_mapping,matches_prefix

def unavailable_error():return ServiceError(503,'UPSTREAM_UNAVAILABLE','공식 지역 정보를 확인할 수 없습니다. 지역을 직접 선택해 주세요.',True)
def need_consent():return ServiceError(403,'POLICY_BLOCKED','위치 사용에 대한 명시적인 동의가 필요합니다.')
def invalid():return ServiceError(422,'VALIDATION_ERROR','지역 또는 조회 조건을 확인해 주세요.')

def page(items,q,scope):
    # Bounded public pagination; cursor tied to scope and snapshot digest, no personal data.
    sig=hashlib.sha256(json.dumps([scope,[str(getattr(i,'id',getattr(i,'code',''))) for i in items]],ensure_ascii=False).encode()).hexdigest()[:24]
    offset=0
    if q.cursor:
        try:
            marker,number=q.cursor.split(':');offset=int(number)
            if marker!=sig or not 0<=offset<=len(items):raise ValueError()
        except (ValueError,TypeError):raise invalid() from None
    end=offset+q.limit
    return items[offset:end],f'{sig}:{end}' if end<len(items) else None

class LiveService:
    def __init__(self,store=None,mapping=None,cfg=None):self.store=store or SnapshotStore();self.mapping=mapping;self.cfg=cfg or get_settings()
    def maps(self):
        if self.mapping is not None:return self.mapping
        return load_mapping(self.cfg)
    def region(self,code):
        try:r=self.maps().get(code)
        except Exception:raise unavailable_error() from None
        if r is None:raise invalid()
        return r
    def regions(self,q):
        try:rows=self.maps().regions
        except Exception:raise unavailable_error() from None
        data=[d.Region(code=r.code,name=r.name,parent_code=r.parent_code) for r in rows if (q.parent_code is None or r.parent_code==q.parent_code) and (q.q is None or q.q in r.name)]
        items,cursor=page(sorted(data,key=lambda r:r.code),q,['regions',q.q,q.parent_code]);return {'items':items,'next_cursor':cursor}
    def resolve(self,p,*,consent=False,third_party=False,http=None):
        if not consent or not third_party:raise need_consent()
        if not (reviewed('map',self.cfg) and self.cfg.enable_external_geocoder_test):raise unavailable_error()
        # No third party request unless operator and client expressly allow it. No cache/log.
        try:
            pt=point(p.latitude,p.longitude);key=self.cfg.map_server_api_key.get_secret_value()
            if not key:raise Unavailable('key')
            http=http or HTTP(RedisBudget());raw=http.get('map',{'x':pt.longitude,'y':pt.latitude,'input_coord':'WGS84'},{'Authorization':'KakaoAK '+key});doc=json.loads(raw)
            rows=[r for r in doc['documents'] if r['region_type']=='H'];
            if len(rows)!=1:raise Unavailable('ambiguous')
            r=self.region(rows[0]['code'])
            return d.Region(code=r.code,name=r.name,parent_code=r.parent_code)
        except ServiceError:raise
        except Exception:raise unavailable_error() from None
    def facilities(self,q,kind,*,consent=False):
        out=d.LiveAED if kind=='aed' else d.LiveShelter;cls=d.AED if kind=='aed' else d.Shelter
        if not self.cfg.enable_integrations_test:return out(items=None,status=unavailable())
        if q.coordinates is not None and not consent:raise need_consent()
        try:
            coord=point(q.coordinates.latitude,q.coordinates.longitude) if q.coordinates else None
            region=self.region(q.region_code) if q.region_code else None
            if kind=='aed':kinds=['aed']
            else:
                t=getattr(q,'disaster_type',None)
                if t not in (None,'earthquake','civil_defense'):raise invalid()
                kinds=['earthquake','civil'] if t is None else ['earthquake' if t=='earthquake' else 'civil']
            data=[];metas=[]
            for k in kinds:
                raw,meta=self.store.load(k)
                # Combined query needs both snapshots, otherwise never imply complete coverage.
                if raw is None:return out(items=None,status=unavailable())
                metas.append(meta)
                for r in raw:
                    a=cls.model_validate_json(json.dumps(r,ensure_ascii=False))
                    if coord is not None:
                        dist=distance(coord,a.coordinates)
                        if dist>q.radius_m:continue
                        a=a.model_copy(update={'distance_m':round(dist,1)})
                    elif not a.address or not any(matches_prefix(a.address,prefix) for prefix in region.address_prefixes):continue
                    data.append(a)
            data=sorted(data,key=lambda a:(a.distance_m if a.distance_m is not None else 0,a.name,str(a.id)))[:q.limit]
            meta=min(metas,key=lambda m:m.fetched_at)
            if any(m.freshness!='fresh' for m in metas):
                if not data:return out(items=None,status=unavailable())
                meta=meta.model_copy(update={'freshness':'stale'})
            # Each facility carries its own provider source and timestamps; combined response meta reflects oldest.
            return out(items=data,status=meta)
        except ServiceError:raise
        except Exception:return out(items=None,status=unavailable())
    def disasters(self,q):
        if not self.cfg.enable_integrations_test:return d.LiveDisaster(items=None,status=unavailable())
        try:
            if not q.region_code:return d.LiveDisaster(items=None,status=unavailable())
            r=self.region(q.region_code);raw,meta=self.store.load('disaster')
            if raw is None or not r.disaster_names:return d.LiveDisaster(items=None,status=unavailable())
            data=[]
            for x in raw:
                # Match explicit reviewed recipient names only, including parent/broadcast aliases if configured.
                names={n.strip() for n in x['names'].split(',')}
                if not names.intersection(r.disaster_names):continue
                v=d.Disaster.model_validate_json(json.dumps(x['record'],ensure_ascii=False));
                if v.issued_at>=NOW()-timedelta(hours=24):data.append(v.model_copy(update={'region_code':r.code}))
            if meta.freshness!='fresh' and not data:return d.LiveDisaster(items=None,status=unavailable())
            items,cursor=page(sorted(data,key=lambda a:(a.issued_at,str(a.id)),reverse=True),q,['disaster',r.code,str(meta.fetched_at)])
            return d.LiveDisaster(items=items,status=meta,next_cursor=cursor)
        except ServiceError:raise
        except Exception:return d.LiveDisaster(items=None,status=unavailable())
    def air(self,q):
        measurement=None;alerts=None;mm=unavailable();am=unavailable()
        if not self.cfg.enable_integrations_test:return d.AirQuality(measurement=None,alerts=None,measurement_status=mm,alert_status=am)
        try:
            r=self.region(q.region_code) if q.region_code else self.maps().station(q.station_id)
            if r is None:raise invalid()
        except ServiceError:raise
        except Exception:return d.AirQuality(measurement=None,alerts=None,measurement_status=mm,alert_status=am)
        if r.station_name:
            try:
                raw,meta=self.store.load('air',str(r.id))
                if raw and len(raw)==1:
                    v=d.AirMeasurement.model_validate_json(json.dumps(raw[0],ensure_ascii=False));age=NOW()-v.measured_at
                    if v.station_id==r.id and v.station_name==r.station_name and -timedelta(minutes=5)<=age<=timedelta(hours=3):
                        measurement=v;mm=meta.model_copy(update={'observed_at':v.measured_at,'freshness':'stale' if age>timedelta(minutes=90) else meta.freshness})
            except Exception:measurement=None;mm=unavailable()
        if r.air_district and r.air_zone:
            try:
                raw,meta=self.store.load('alert')
                if raw is not None:
                    results=[]
                    for x in raw:
                        if x['district']==r.air_district and x['zone']==r.air_zone:
                            v=d.AirAlert.model_validate_json(json.dumps(x['record'],ensure_ascii=False))
                            if v.ended_at is None:results.append(v.model_copy(update={'region_code':r.code}))
                    if results or meta.freshness=='fresh':alerts=results;am=meta
            except Exception:alerts=None;am=unavailable()
        return d.AirQuality(measurement=measurement,alerts=alerts,measurement_status=mm,alert_status=am)
    def infections(self,q):
        try:
            raw,meta=self.store.load('infection')
            if raw is None:return d.LiveInfection(items=None,status=unavailable())
            # RSS is national, not region-specific. No inference from selected region.
            if q.region_code is not None:return d.LiveInfection(items=None,status=unavailable())
            data=[d.Infection.model_validate_json(json.dumps(x,ensure_ascii=False)) for x in raw]
            data=[x for x in data if q.topic is None or q.topic in x.title]
            if meta.freshness!='fresh' and not data:return d.LiveInfection(items=None,status=unavailable())
            items,cursor=page(sorted(data,key=lambda a:(a.published_at,str(a.id)),reverse=True),q,['infection',q.topic,str(meta.fetched_at)])
            return d.LiveInfection(items=items,status=meta,next_cursor=cursor)
        except ServiceError:raise
        except Exception:return d.LiveInfection(items=None,status=unavailable())
    def tool_aed(self,p):
        if p.use_consented_location:return d.LiveAED(items=None,status=unavailable()) # no raw coordinates in AI context
        return self.facilities(d.LocationSearch(region_code=p.region_code,limit=p.limit),'aed')
    def tool_shelters(self,p):
        if p.use_consented_location:return d.LiveShelter(items=None,status=unavailable())
        return self.facilities(d.ShelterSearch(region_code=p.region_code,limit=p.limit,disaster_type=p.disaster_type),'shelter')
    def tool_disasters(self,p):return self.disasters(d.LiveQuery(region_code=p.region_code,limit=10))
    def tool_infections(self,p):return self.infections(d.InfectionQuery(region_code=p.region_code,topic=p.topic,limit=10))


def render_live(out,revision):
    """Deterministic render; untrusted upstream content never fed back to LLM.
    Alert/disaster details remain unmodified on dedicated UI, not generated instructions.
    """
    if isinstance(out,d.LocationAction):return d.ChatResult(mode='live',answer='위치 사용은 앱에서 직접 동의해 주세요.',actions=['request_location'],revision=revision)
    if isinstance(out,d.AirQuality):
        parts=[]
        for label,meta in [('측정',out.measurement_status),('공식 경보',out.alert_status)]:
            parts.append(f'{label}: '+('조회 불가 (없다는 뜻 아님)' if meta.freshness=='unavailable' else f'{"갱신 지연" if meta.freshness=="stale" else "조회 성공"} / 한국환경공단 / 조회 {meta.fetched_at.isoformat()}'))
        if out.measurement:
            m=out.measurement;parts.append(f'측정소 {m.station_name}, 측정 {m.measured_at.isoformat()}, PM10 {m.pm10 if m.pm10 is not None else "미확인"}, PM2.5 {m.pm25 if m.pm25 is not None else "미확인"} (µg/m³)')
        if out.alerts is not None:
            parts.append(f'해당 권역에서 조회된 미해제 기록 {len(out.alerts)}건. 실제 경보 상태는 공식 화면에서 확인하세요.')
        return d.ChatResult(mode='live',answer='\n'.join(parts),revision=revision)
    if isinstance(out,(d.LiveAED,d.LiveShelter,d.LiveDisaster,d.LiveInfection)):
        meta=out.status
        if meta.freshness=='unavailable':msg='공식 정보를 조회할 수 없습니다. 시설 또는 경보가 없다는 의미가 아닙니다.'
        else:msg=f'{meta.source.agency if meta.source else "공식 제공기관"} 조회 {meta.fetched_at.isoformat()} / {"갱신 지연" if meta.freshness=="stale" else "조회 성공"}. 이번 조회 결과 {len(out.items)}건. 별도 정보 화면에서 원문과 최신 상태를 확인하세요. 안전 여부를 보장하지 않습니다.'
        actions=['open_aed_map'] if isinstance(out,d.LiveAED) else ['open_shelter_map'] if isinstance(out,d.LiveShelter) else []
        return d.ChatResult(mode='live',answer=msg,actions=actions,revision=revision)
    return d.ChatResult(mode='live',answer='실시간 정보는 별도 화면에서 확인하세요.',revision=revision)
