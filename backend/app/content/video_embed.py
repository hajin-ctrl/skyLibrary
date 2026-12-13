"""Strict opt-in embedded-player metadata and rights validation.
An approved source link alone does not imply embedded playback rights.
"""
import re,json
from backend.app.core.errors import ServiceError

def validate_url(value):
    if not isinstance(value,str) or not re.fullmatch(r'https://www\.youtube(?:-nocookie)?\.com/embed/[A-Za-z0-9_-]{11}',value):
        raise ServiceError(422,'VALIDATION_ERROR','승인된 YouTube 임베드 주소 형식이 필요합니다.')
    return value

def validate_rights(note,source_ids):
    try:
        x=json.loads(note);rights=x['source_rights']
        if set(rights)!=set(source_ids) or not rights or not all(v.get('embedded_playback') is True and v.get('online_display') is True and isinstance(v.get('embed_evidence_ref'),str) and v['embed_evidence_ref'].strip() for v in rights.values()):raise ValueError()
    except (TypeError,ValueError,KeyError,AttributeError):raise ServiceError(409,'INVALID_STATE','별도 임베드 이용허가 증빙이 필요합니다.') from None
