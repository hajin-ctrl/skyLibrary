"""Fixed official endpoints. Raw network responses are never logged or passed to LLMs.
No requests from arbitrary client URLs. Snapshot refresh only, except consented geocoder.
"""
from datetime import datetime, timezone, timedelta
from email.utils import parsedate_to_datetime
from uuid import uuid5, NAMESPACE_URL
from zoneinfo import ZoneInfo
from urllib.parse import urlparse
import json, math, re, time, logging
import xml.etree.ElementTree as ET
import httpx
from backend.contracts import models as d

KST=ZoneInfo('Asia/Seoul')
UTC=timezone.utc
NOW=lambda:datetime.now(UTC)
# key: url, source page, provider, title, fresh seconds, maximum stale seconds
SPECS={
 'aed':('https://apis.data.go.kr/B552657/AEDInfoInqireService/getEgytAedManageInfoInqire','https://www.data.go.kr/data/15000652/openapi.do','국립중앙의료원','전국 AED 정보',86400,259200),
 'earthquake':('https://www.safetydata.go.kr/V2/api/DSSP-IF-10943','https://safetydata.go.kr/disaster-data/view?dataSn=1339','행정안전부','지진옥외대피장소',86400,259200),
 'civil':(None,'https://www.data.go.kr/data/15021098/standard.do','행정안전부','민방위대피시설 표준데이터',86400,259200),
 'disaster':('https://www.safetydata.go.kr/V2/api/DSSP-IF-00247','https://www.data.go.kr/data/15134001/openapi.do','행정안전부','긴급재난문자',180,900),
 'air':('https://apis.data.go.kr/B552584/ArpltnInforInqireSvc/getMsrstnAcctoRltmMesureDnsty','https://www.data.go.kr/data/15073861/openapi.do','한국환경공단','에어코리아 측정소별 실시간 측정정보',3600,10800),
 'stations':('https://apis.data.go.kr/B552584/MsrstnInfoInqireSvc/getMsrstnList','https://www.data.go.kr/data/15073877/openapi.do','한국환경공단','측정소 정보',86400,259200),
 'alert':('https://apis.data.go.kr/B552584/UlfptcaAlarmInqireSvc/getUlfptcaAlarmInfo','https://www.data.go.kr/data/15073885/openapi.do','한국환경공단','에어코리아 미세먼지 경보 발령 현황',600,1800),
 'infection':('https://www.kdca.go.kr/kdcaBbs/kdca/41/rssList.do','https://www.kdca.go.kr/kdca/4912/subview.do','질병관리청','보도자료 RSS',43200,172800),
 'map':('https://dapi.kakao.com/v2/local/geo/coord2regioncode.json','https://developers.kakao.com/docs/ko/local/dev-guide','카카오','좌표로 행정구역 정보 변환',0,0),
}
class Unavailable(Exception): pass

def stable(s): return uuid5(NAMESPACE_URL,'skylibrary:task12:'+s)
def source(kind,at,url=None):
    _,link,agency,title,_,_=SPECS[kind]
    return d.Source(source_id=stable(kind),agency=agency,title=title,source_url=url or link,published_on=None,fetched_at=at)
def dt(value):
    # Korea local timestamps; air providers occasionally use 24:00.
    v=str(value).replace('/','-').strip(); rollover=' 24:00' in v
    if rollover:v=v.replace(' 24:00',' 00:00')
    try:r=datetime.fromisoformat(v)
    except ValueError:raise Unavailable('timestamp') from None
    if len(v)<16:raise Unavailable('timestamp')
    if not r.tzinfo:r=r.replace(tzinfo=KST)
    return r.astimezone(UTC)+timedelta(days=int(rollover))
def require_text(v,n=500):
    if not isinstance(v,str) or not v.strip() or len(v)>n:raise Unavailable('field')
    return v

def point(lat,lon):
    p=d.Coordinates(latitude=float(lat),longitude=float(lon))
    if not 32<=p.latitude<=39 or not 123<=p.longitude<=133:raise Unavailable('coordinate')
    return p

def distance(a,b):
    x,y=math.radians(a.latitude),math.radians(b.latitude); dx=y-x; dy=math.radians(b.longitude-a.longitude)
    v=math.sin(dx/2)**2+math.cos(x)*math.cos(y)*math.sin(dy/2)**2
    return 6371008.8*2*math.asin(math.sqrt(min(1,max(0,v))))

def xml(raw):
    text=raw.decode('utf-8-sig')
    if '<!DOCTYPE' in text.upper() or '<!ENTITY' in text.upper():raise Unavailable('xml')
    return ET.fromstring(text)

def public_page(raw,kind):
    if kind=='aed':
        root=xml(raw)
        if root.tag!='response' or root.findtext('header/resultCode')!='00':raise Unavailable('provider error')
        body=root.find('body'); total=int(body.findtext('totalCount')); page=int(body.findtext('pageNo'))
        rows=[{x.tag:x.text for x in item} for item in body.findall('items/item')]
    else:
        obj=json.loads(raw); envelope=obj.get('response',obj); header=envelope['header']; body=envelope['body']
        if str(header.get('resultCode')) not in ('00','0'):raise Unavailable('provider error')
        if isinstance(body,dict):
            total=int(body['totalCount']);page=int(body['pageNo']);rows=body.get('items',[] if total==0 else None)
            if isinstance(rows,dict):rows=rows.get('item')
        elif isinstance(body,list):
            # SafetyData response contract variant: top-level pagination fields only, never infer total from page length.
            total=int(envelope['totalCount']);page=int(envelope['pageNo']);rows=body
        else:raise Unavailable('response shape')
    if not isinstance(rows,list) or any(not isinstance(x,dict) for x in rows) or total<0 or page<1 or len(rows)>total:raise Unavailable('response shape')
    return total,page,rows

class HTTP:
    def __init__(self,quota,transport=None):self.quota=quota;self.transport=transport
    def get(self,kind,params,headers=None):
        url=SPECS[kind][0]
        if not url:raise Unavailable('manual source')
        # Suppress httpx INFO URL (API key, optional geocoder coordinates).
        logging.getLogger('httpx').setLevel(logging.WARNING);logging.getLogger('httpcore').setLevel(logging.WARNING)
        for attempt in range(2 if kind!='map' else 1):
            self.quota(kind)
            try:
                with httpx.Client(timeout=httpx.Timeout(4,connect=2),follow_redirects=False,trust_env=False,transport=self.transport) as client:
                    with client.stream('GET',url,params=params,headers=headers) as r:
                        if r.status_code==429:raise Unavailable('quota')
                        if r.status_code>=500:raise httpx.TransportError('upstream')
                        if r.status_code!=200:raise Unavailable('upstream')
                        raw=bytearray();deadline=time.monotonic()+8
                        for chunk in r.iter_bytes():
                            raw.extend(chunk)
                            if len(raw)>4_000_000 or time.monotonic()>deadline:raise Unavailable('response limit')
                        return bytes(raw)
            except httpx.TransportError:
                if attempt:raise Unavailable('network') from None
                time.sleep(.15)
        raise Unavailable('network')
    def pages(self,kind,key,params,*,size=100,cap=100):
        if not key:raise Unavailable('missing key')
        rows=[]; expected=None; seen_pages=set()
        for p in range(1,cap+1):
            q={**params,('ServiceKey' if kind=='aed' else 'serviceKey'):key,'pageNo':p,'numOfRows':size}
            if kind!='aed':q['returnType']='json'
            total,page,items=public_page(self.get(kind,q),kind)
            if page!=p or (expected is not None and total!=expected) or total>size*cap or len(items)!=min(size,max(0,total-(p-1)*size)):raise Unavailable('incomplete pagination')
            signature=json.dumps(items,sort_keys=True,ensure_ascii=False)
            if items and signature in seen_pages:raise Unavailable('repeated page')
            seen_pages.add(signature);expected=total;rows.extend(items)
            if len(rows)==total:return rows
        raise Unavailable('incomplete pagination')

def aed_row(r,at):
    pos=point(r['wgs84Lat'],r['wgs84Lon']);name=require_text(r['org']);addr=require_text(r['buildAddress']);place=r.get('buildPlace') or None
    # Stable composite identity, never use row number or manager contact information.
    ident=stable('aed:'+json.dumps([name,addr,place,pos.model_dump()],ensure_ascii=False,sort_keys=True))
    return d.AED(id=ident,name=name,address=addr,coordinates=pos,distance_m=None,availability='unknown',observed_at=None,fetched_at=at,expires_at=at+timedelta(seconds=SPECS['aed'][4]),source=source('aed',at),opening_hours=None,manager_name=None,access_note=place)

def shelter_row(r,at,kind='earthquake'):
    # Civil snapshot accepts only operator-normalized WGS84 rows, never ambiguous TM coordinates.
    if kind=='earthquake':
        name=require_text(r['VT_ACMDFCLTY_NM']);addr=require_text(r.get('RN_DTL_ADRES') or r['EQK_ACMDFCLTY_ADRES']);pos=point(r['LA'],r['LO']);ident=str(r['ARCD'])+':'+str(r['ACMDFCLTY_SN']);obs=None
    else:
        name=require_text(r['name']);addr=require_text(r['address']);pos=point(r['latitude'],r['longitude']);ident=require_text(r['id']);obs=dt(r['observed_at'])
    return d.Shelter(id=stable(kind+':'+ident),name=name,address=addr,coordinates=pos,distance_m=None,availability='unknown',observed_at=obs,fetched_at=at,expires_at=at+timedelta(seconds=SPECS[kind][4]),source=source(kind,at),shelter_type='earthquake_outdoor' if kind=='earthquake' else 'civil_defense',disaster_types=['earthquake' if kind=='earthquake' else 'civil_defense'])

def air_row(r,station,at):
    def value(p):
        x=r.get(p+'Value');flag=r.get(p+'Flag')
        if flag not in (None,'','-') or x in (None,'','-'):return None,None
        x=float(x)
        if not math.isfinite(x) or x<0:raise Unavailable('measurement')
        g=str(r.get(p+'Grade1h',''));return x,g if g in ('1','2','3','4') else None
    a,ag=value('pm10');b,bg=value('pm25');measured=dt(r['dataTime'])
    if measured>at+timedelta(minutes=5) or at-measured>timedelta(hours=3) or (a is None and b is None):raise Unavailable('measurement')
    return d.AirMeasurement(station_id=station.id,station_name=station.station_name,measured_at=measured,pm10=a,pm25=b,pm10_grade=ag,pm25_grade=bg)

def alert_row(r,at,region_code):
    issue=dt(r['issueDate']+' '+r['issueTime']);end=None
    if r.get('clearDate') not in (None,'','-') or r.get('clearTime') not in (None,'','-'):
        end=dt(r['clearDate']+' '+r['clearTime'])
        if end<issue:raise Unavailable('alert time')
    return d.AirAlert(id=stable('alert:'+str(r['sn'])+':'+r['issueDate']+':'+r['itemCode']+':'+r['moveName']),region_code=region_code,pollutant=r['itemCode'],alert_level={'주의보':'advisory','경보':'warning'}[r['issueGbn']],issued_at=issue,ended_at=end,source=source('alert',at))

def disaster_row(r,at,region_code):
    return d.Disaster(id=stable('disaster:'+str(r['SN'])),region_code=region_code,disaster_type=require_text(r['DST_SE_NM'],64),body=require_text(r['MSG_CN'],8000),issued_at=dt(r['CRT_DT']),source=source('disaster',at))

def rss_rows(raw,at):
    root=xml(raw);channel=root.find('channel')
    if root.tag!='rss' or channel is None:raise Unavailable('rss')
    results=[]
    for item in channel.findall('item'):
        title=require_text(item.findtext('title'));link=require_text(item.findtext('link'),2048);u=urlparse(link)
        if u.scheme!='https' or u.netloc not in ('www.kdca.go.kr','kdca.go.kr'):raise Unavailable('rss link')
        stamp=parsedate_to_datetime(item.findtext('pubDate'))
        if not stamp.tzinfo or stamp>at+timedelta(minutes=5):raise Unavailable('rss time')
        # Metadata only; no reproduction of article body or generated health advice.
        if re.search(r'감염병|독감|인플루엔자|코로나|홍역|백일해|수두|노로바이러스|결핵|말라리아|호흡기감염|수족구|식중독',title):
            results.append(d.Infection(id=stable(link),title=title,summary='질병관리청 공식 보도자료의 원문을 확인하세요.',published_at=stamp,is_official=True,source=source('infection',at,link)))
    return results
