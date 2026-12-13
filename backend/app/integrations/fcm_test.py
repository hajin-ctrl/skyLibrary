"""FCM HTTP v1 request validation for a separately consented operator test device.
No student registration token, actual delivery, scheduler or database token forwarding.
OAuth bearer supplied by the trusted operator (ADC), never persisted or logged.
"""
import hashlib,hmac,re,json
import httpx
from backend.app.core.config import get_settings
from backend.app.core.errors import ServiceError


def validate_test_message(device_token,access_token,*,consent,transport=None):
    cfg=get_settings();cfg.assert_development()
    if not cfg.enable_fcm_validation_test or consent is not True:raise ServiceError(403,'POLICY_BLOCKED','FCM 시험 기기 동의 및 비공개 설정이 필요합니다.')
    project=cfg.fcm_test_project;allowed=cfg.fcm_test_token_sha256
    if not re.fullmatch(r'[a-z][a-z0-9-]{4,28}[a-z0-9]',project) or not re.fullmatch(r'[a-f0-9]{64}',allowed):raise ServiceError(403,'POLICY_BLOCKED','FCM 시험 프로젝트 설정이 필요합니다.')
    if not isinstance(device_token,str) or not re.fullmatch(r'[A-Za-z0-9_:.-]{20,4096}',device_token) or not hmac.compare_digest(hashlib.sha256(device_token.encode()).hexdigest(),allowed) or not isinstance(access_token,str) or not re.fullmatch(r'[A-Za-z0-9_.~+/-]{20,4096}={0,2}',access_token):raise ServiceError(403,'POLICY_BLOCKED','허용된 시험 기기 및 인증 정보가 필요합니다.')
    # Fixed payload. validate_only prevents actual delivery. No user, location, or emergency details.
    data={'validate_only':True,'message':{'token':device_token,'data':{'kind':'skylibrary_test_validation'}}}
    try:
        with httpx.Client(timeout=httpx.Timeout(8,connect=3),follow_redirects=False,trust_env=False,transport=transport) as client:
            with client.stream('POST',f'https://fcm.googleapis.com/v1/projects/{project}/messages:send',headers={'Authorization':'Bearer '+access_token},json=data) as response:
                if response.status_code!=200:raise ValueError()
                raw=bytearray()
                for part in response.iter_bytes():
                    raw.extend(part)
                    if len(raw)>65536:raise ValueError()
                result=json.loads(raw)
                if not isinstance(result,dict) or not re.fullmatch(r'projects/[A-Za-z0-9_-]+/messages/[^\s/]{1,512}',result.get('name','')):raise ValueError()
        return {'validated':True,'delivered':False}
    except (ValueError,TypeError,httpx.HTTPError):raise ServiceError(503,'UPSTREAM_UNAVAILABLE','FCM 시험 요청 검증 실패',False) from None
