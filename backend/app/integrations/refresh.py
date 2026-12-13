"""Operator/scheduler refreshes. No outbound call on public read endpoints.
Incomplete pagination or malformed rows fails whole snapshot. Old data is marked stale.
"""
from datetime import timedelta
from pathlib import Path
from hashlib import sha256
import csv,json
from .providers import *
from .store import SnapshotStore,RedisBudget,reviewed
from .mapping import load_mapping
from backend.app.core.config import get_settings

def unique(rows):
    result={}
    for r in rows:
        item=r.model_dump(mode='json');k=str(r.id)
        if k in result and result[k]!=item:raise Unavailable('conflicting duplicate')
        result[k]=item
    return list(result.values())

def refresh(kind,cfg=None,store=None,budget=None,http=None):
    cfg=cfg or get_settings();cfg.assert_development()
    if not reviewed(kind,cfg) or not cfg.enable_live_refresh:raise Unavailable('refresh disabled')
    store=store or SnapshotStore();budget=budget or RedisBudget();http=http or HTTP(budget)
    with budget.lock(kind):
        if kind=='air':
            maps=load_mapping(cfg); stations=[r for r in maps.regions if r.station_name]
            if not stations or len(stations)>50:raise Unavailable('station config')
            ok=0
            for st in stations:
                try:
                    at=NOW()
                    if not reviewed('stations',cfg):raise Unavailable('station review')
                    stations_raw=http.pages('stations',cfg.airkorea_station_api_key.get_secret_value(),{'stationName':st.station_name},size=100,cap=5)
                    matched=[r for r in stations_raw if r.get('stationName')==st.station_name and r.get('addr')==st.station_address]
                    if len(matched)!=1:raise Unavailable('station mismatch')
                    raw=http.pages(kind,cfg.airkorea_api_key.get_secret_value(),{'stationName':st.station_name,'dataTerm':'DAILY','ver':'1.4'},size=100,cap=2)
                    # Provider order is not trusted; pick latest measured timestamp. No substitution with old record on malformed latest.
                    if not raw:raise Unavailable('missing measurement')
                    latest=max(raw,key=lambda r:dt(r['dataTime']));rec=air_row(latest,st,at)
                    store.save(kind,str(st.id),[rec.model_dump(mode='json')],at);ok+=1
                except Exception:store.failed(kind,str(st.id))
            return {'provider':kind,'success_scopes':ok,'total_scopes':len(stations)}
        try:
            at=NOW()
            if kind=='aed':
                raw=http.pages(kind,cfg.aed_api_key.get_secret_value(),{},size=1000,cap=150)
                rows=unique([aed_row(r,at) for r in raw]);
                if not rows:raise Unavailable('empty nationwide catalog')
            elif kind=='earthquake':
                raw=http.pages(kind,cfg.shelter_api_key.get_secret_value(),{},size=100,cap=300)
                rows=unique([shelter_row(r,at) for r in raw]);
                if not rows:raise Unavailable('empty nationwide catalog')
            elif kind=='disaster':
                # No inferred coverage; snapshot bounded to last 24h and region names preserved.
                raw=http.pages(kind,cfg.disaster_api_key.get_secret_value(),{'crtDt':(at.astimezone(KST)-timedelta(days=1)).strftime('%Y%m%d')},size=100,cap=20)
                rows=[];seen={}
                for r in raw:
                    v=disaster_row(r,at,'UNMAPPED');names=require_text(r['RCPTN_RGN_NM'],4000)
                    if v.issued_at>at+timedelta(minutes=5):raise Unavailable('future data')
                    if v.issued_at<at-timedelta(hours=24):continue
                    item={'record':v.model_dump(mode='json'),'names':names};k=str(v.id)
                    if k in seen and seen[k]!=item:raise Unavailable('conflicting duplicate')
                    seen[k]=item
                rows=list(seen.values())
            elif kind=='alert':
                raw=[]
                for year in {at.astimezone(KST).year,at.astimezone(KST).year-1}:
                    raw.extend(http.pages(kind,cfg.airkorea_alert_api_key.get_secret_value(),{'year':year},size=100,cap=100))
                seen={}
                for r in raw:
                    v=alert_row(r,at,'UNMAPPED');district=require_text(r['districtName']);zone=require_text(r['moveName'])
                    if v.issued_at>at+timedelta(minutes=5) or (v.ended_at and v.ended_at>at+timedelta(minutes=5)):raise Unavailable('future data')
                    if v.ended_at is not None:continue
                    item={'record':v.model_dump(mode='json'),'district':district,'zone':zone};k=str(v.id)
                    if k in seen and seen[k]!=item:raise Unavailable('conflicting duplicate')
                    seen[k]=item
                rows=list(seen.values())
            elif kind=='infection':rows=unique(rss_rows(http.get(kind,{'row':50}),at))
            else:raise Unavailable('manual import required')
            store.save(kind,'global',rows,at)
            return {'provider':kind,'rows':len(rows)}
        except Exception:
            store.failed(kind,'global');raise Unavailable('refresh failed') from None

def import_civil(csv_path,manifest_path,store=None,cfg=None):
    """Explicit approved official CSV; use column mapping from actual header, not guessed fields.
    Only WGS84 geographic coordinates accepted. No old project data permitted.
    """
    cfg=cfg or get_settings()
    if not reviewed('civil',cfg):raise Unavailable('civil disabled')
    m=json.loads(Path(manifest_path).read_text(encoding='utf-8'));p=Path(csv_path)
    if p.stat().st_size>50_000_000:raise Unavailable('csv size')
    raw=p.read_bytes()
    if set(m)!={'source_url','sha256','encoding','columns','crs','reviewed_by','snapshot_at','complete_snapshot','active_status_values','inactive_status_values'} or m['source_url'] not in ('https://www.data.go.kr/data/15021098/standard.do','https://file.localdata.go.kr/file/civil_defense_shelter_info/info') or m['sha256']!=sha256(raw).hexdigest() or m['crs']!='EPSG:4326' or not m['reviewed_by'] or m['complete_snapshot'] is not True:raise Unavailable('manifest')
    if m['encoding'] not in ('utf-8-sig','cp949'):raise Unavailable('encoding')
    at=NOW();observed=dt(m['snapshot_at'])
    if not timedelta(0)<=at-observed<=timedelta(days=3):raise Unavailable('old snapshot')
    columns=m['columns'];required={'id','name','address','latitude','longitude','status'}
    active=m['active_status_values'];inactive=m['inactive_status_values']
    if not isinstance(active,list) or not active or not isinstance(inactive,list) or not all(isinstance(x,str) and x.strip() for x in active+inactive) or set(active)&set(inactive):raise Unavailable('status mapping')
    if set(columns)!=required or len(set(columns.values()))!=len(required):raise Unavailable('column mapping')
    import io
    reader=csv.DictReader(io.StringIO(raw.decode(m['encoding'])))
    if not set(columns.values()).issubset(reader.fieldnames or []):raise Unavailable('header')
    rows=[]
    for r in reader:
        item={k:r[v] for k,v in columns.items()}
        if item['status'] in inactive:continue
        if item['status'] not in active:raise Unavailable('unknown facility status')
        item['observed_at']=m['snapshot_at'];rows.append(shelter_row(item,observed,'civil'))
    data=unique(rows)
    if not data:raise Unavailable('empty snapshot')
    (store or SnapshotStore()).save('civil','global',data,observed)
    return len(data)
