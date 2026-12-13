"""Development-only public data endpoints; no authentication dependency for guest paths."""
from fastapi import APIRouter,Depends,Request,Header
from backend.app.core.config import get_settings
from backend.app.core.errors import ServiceError
from backend.app.api.auth_router import body
from backend.app.api.router import success
from backend.app.api.learning_router import query
from backend.contracts import models as d
from backend.app.integrations.service import LiveService

def gate():
    s=get_settings();s.assert_development()
    if not s.enable_integrations_test:raise ServiceError(403,'POLICY_BLOCKED','개발용 공공데이터 기능이 비활성화되어 있습니다.')

def live_query(cls):
    from uuid import UUID
    from pydantic import ValidationError
    def parse(request:Request):
        p=request.query_params
        if set(p.keys())-set(cls.model_fields) or len(p.multi_items())!=len(p):raise ServiceError(422,'VALIDATION_ERROR','조회 조건을 확인하세요.')
        v=dict(p)
        try:
            if 'limit' in v:v['limit']=int(v['limit'])
            if 'station_id' in v:v['station_id']=UUID(v['station_id'])
            return cls.model_validate(v)
        except (ValueError,ValidationError):raise ServiceError(422,'VALIDATION_ERROR','조회 조건을 확인하세요.') from None
    return parse

live_router=APIRouter(prefix='/api/v1',dependencies=[Depends(gate)])
@live_router.get('/locations/aed',operation_id='aed_region')
def aed_region(request:Request,q=Depends(live_query(d.RegionFacilityQuery))):return success(request,LiveService().facilities(d.LocationSearch(region_code=q.region_code,limit=q.limit),'aed'))
@live_router.get('/locations/shelters',operation_id='shelter_region')
def shelter_region(request:Request,q=Depends(live_query(d.RegionShelterQuery))):return success(request,LiveService().facilities(d.ShelterSearch(region_code=q.region_code,limit=q.limit,disaster_type=q.disaster_type),'shelter'))
@live_router.post('/locations/aed/search',operation_id='aed_search')
def aed_search(request:Request,p=Depends(body(d.LocationSearch)),x_location_consent:str=Header(default='')):return success(request,LiveService().facilities(p,'aed',consent=x_location_consent=='granted'))
@live_router.post('/locations/shelters/search',operation_id='shelter_search')
def shelter_search(request:Request,p=Depends(body(d.ShelterSearch)),x_location_consent:str=Header(default='')):return success(request,LiveService().facilities(p,'shelter',consent=x_location_consent=='granted'))
@live_router.get('/regions',operation_id='regions')
def regions(request:Request,q=Depends(live_query(d.RegionQuery))):return success(request,LiveService().regions(q))
@live_router.post('/regions/resolve',operation_id='region_resolve')
def resolve(request:Request,p=Depends(body(d.Coordinates)),x_location_consent:str=Header(default=''),x_third_party_location_consent:str=Header(default='')):return success(request,LiveService().resolve(p,consent=x_location_consent=='granted',third_party=x_third_party_location_consent=='granted'))
@live_router.get('/disasters',operation_id='disasters')
def disasters(request:Request,q=Depends(live_query(d.LiveQuery))):return success(request,LiveService().disasters(q))
@live_router.get('/air-quality',operation_id='air_quality')
def air(request:Request,q=Depends(live_query(d.AirQuery))):return success(request,LiveService().air(q))
@live_router.get('/infections',operation_id='infections')
def infections(request:Request,q=Depends(live_query(d.InfectionQuery))):return success(request,LiveService().infections(q))
