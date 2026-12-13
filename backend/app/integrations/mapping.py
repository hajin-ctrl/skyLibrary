"""Operator-reviewed region/station mapping; no guessed administrative codes.
Importing official mappings is a separate, explicit operator action.
"""
from pathlib import Path
from hashlib import sha256
from pydantic import BaseModel,ConfigDict,Field,model_validator
from backend.app.core.config import get_settings
from .providers import stable,Unavailable
from uuid import UUID

class RegionMap(BaseModel):
    model_config=ConfigDict(extra='forbid',strict=True)
    code:str=Field(pattern=r'^\d{2,10}$')
    name:str=Field(min_length=1,max_length=100) # full official region name
    parent_code:str|None=None
    address_prefixes:list[str]=Field(min_length=1,max_length=20)
    disaster_names:list[str]=Field(default_factory=list,max_length=20)
    air_district:str|None=None
    air_zone:str|None=None
    station_name:str|None=None
    station_address:str|None=None
    @property
    def id(self):return stable('station:'+self.code+':'+str(self.station_name))
    @model_validator(mode='after')
    def valid(self):
        if any(not x.strip() or len(x)>100 for x in self.address_prefixes+self.disaster_names):raise ValueError('mapping')
        if bool(self.air_district)!=bool(self.air_zone):raise ValueError('explicit alert zone required')
        if bool(self.station_name)!=bool(self.station_address):raise ValueError('station address required')
        if self.station_name is not None and not 1<=len(self.station_name)<=30:raise ValueError('station')
        return self
class Mapping(BaseModel):
    model_config=ConfigDict(extra='forbid',strict=True)
    reviewed_by:str=Field(min_length=1,max_length=100)
    official_source:str=Field(min_length=1,max_length=500)
    regions:list[RegionMap]=Field(min_length=1,max_length=5000)
    @model_validator(mode='after')
    def validate_codes(self):
        codes={r.code:r for r in self.regions}
        if len(codes)!=len(self.regions):raise ValueError('duplicate')
        for r in self.regions:
            seen={r.code};p=r.parent_code
            while p is not None:
                if p in seen or p not in codes:raise ValueError('invalid hierarchy')
                seen.add(p);p=codes[p].parent_code
        return self
    def get(self,code):
        return next((r for r in self.regions if r.code==code),None)
    def station(self,id):
        return next((r for r in self.regions if r.station_name and r.id==id),None)

def load_mapping(cfg=None):
    cfg=cfg or get_settings()
    if not cfg.live_mapping_path or not cfg.live_mapping_sha256:raise Unavailable('mapping missing')
    p=Path(cfg.live_mapping_path)
    if p.stat().st_size>3_000_000:raise Unavailable('mapping size')
    raw=p.read_bytes()
    if sha256(raw).hexdigest()!=cfg.live_mapping_sha256:raise Unavailable('mapping hash')
    return Mapping.model_validate_json(raw)

def matches_prefix(addr,prefix):return addr==prefix or addr.startswith(prefix+' ')
