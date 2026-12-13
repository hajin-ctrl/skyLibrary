# TASK-12 개발 전용 공공데이터 실행 가이드

실제 이용 신청·키·허용범위 확인 없이 활성화하지 않는다. 본 패키지에는 실제 외부 데이터, 실키, 실제 지역/측정소 매핑 파일이 없다. 기존 공개 플래그는 반드시 false. 실제 학생 데이터 및 정밀 위치의 테스트 금지(성인 개발자/합성 입력만). 공식 문서 조사와 인증된 실호출은 별개다.

## 1. 자료 및 환경 준비
- PROVIDER_CATALOG.csv의 공식 링크에서 계정/활용 신청, 운영 및 개발 계정 쿼터, 데이터 이용·가공·캐시·재배포 허용 범위를 확인하고 기록한다. 특히 재난문자 및 AirKorea는 변경금지 조건이 있으므로 스키마 변환과 표시 방식까지 제공기관 확인이 필요하다. 운영 공개는 이 단계 범위 밖이다.
- 키는 `.env`에 발급받은 **Decoding 원본 값**을 입력한다. URL 인코딩은 HTTP 라이브러리가 수행한다. 키가 포함된 요청 URL 및 오류 본문을 출력하거나 공유하지 않는다. `.env`는 Git에 올리지 않는다.
- mapping JSON은 공식 최신 행정구역 코드, 지역별 주소 접두사, 재난문자 수신지역 명칭, 공식 대기질 경보 권역 및 측정소 이름/주소를 대조한 뒤 별도 생성한다. `MAPPING_TEMPLATE.json`은 필드 템플릿으로 실제 데이터가 아니며 그대로 등록 불가. 지역 전체 이름을 사용하고, 하위 지역/전국 방송 수신 대상도 실제 문서와 확인한 경우에만 명시한다. 임의 추정 매핑 금지. 지역 수 최대 5,000개, 자동 측정 갱신 지역 최대 50개(초기 개발 제한). 동일 명칭 측정소는 정확한 주소로 구별한다. 필요시 공식 행정표준코드 관리시스템 및 AirKorea 가이드에서 최신 자료 확보.
- 매핑 및 CSV/manifest는 `data/integrations/private/`에 보관하고 SHA-256 기록. 이 경로는 Git 및 이미지에서 제외되며 opt-in compose에서 읽기 전용 마운트된다. 매핑 해시 변경 시 재검수/재설정한다. PowerShell: `(Get-FileHash .\data\integrations\private\mapping.json -Algorithm SHA256).Hash.ToLower()`.

## 2. Windows 실행
프로젝트 루트, Docker Desktop 실행 후:
```powershell
py -3.12 scripts/init_env.py
```
기존 `.env`가 존재하면 수동으로 신규 설정을 추가. `.env.example` 참조. 운영 공개 플래그 4개 false 유지. 아래는 허용 확인을 완료한 **개발 운영자**만 설정할 항목이며 임의 값을 입력하지 않는다.
```dotenv
ENABLE_INTEGRATIONS_TEST=false
ENABLE_LIVE_REFRESH=false
LIVE_REVIEWED_PROVIDERS=
LIVE_DAILY_REQUEST_LIMIT=1000
LIVE_MAPPING_PATH=/app/data/integrations/private/mapping.json
LIVE_MAPPING_SHA256=
AED_API_KEY=
SHELTER_API_KEY=
DISASTER_API_KEY=
AIRKOREA_API_KEY=
AIRKOREA_STATION_API_KEY=
AIRKOREA_ALERT_API_KEY=
MAP_SERVER_API_KEY=
ENABLE_EXTERNAL_GEOCODER_TEST=false
```
`LIVE_REVIEWED_PROVIDERS`는 확인 완료한 provider ID만 쉼표 구분(`aed,earthquake,civil,disaster,air,stations,alert,infection,map` 중 해당 항목). 검수 기록 원본은 운영자가 별도로 보관. 플래그는 허가를 증명하지 않는다. `ENABLE_LIVE_REFRESH`는 자동/수동 네트워크 갱신의 별도 허용 플래그, geocoder는 추가 opt-in. 개인 위치의 외부 전송은 기본 비활성.
```powershell
docker compose -f docker-compose.yml -f docker-compose.live.yml --profile workers --profile live up -d --build
docker compose -f docker-compose.yml -f docker-compose.live.yml exec -T api python -m scripts.task12_live status
```
기본 compose의 DB/Redis/Ollama는 외부 공개 안 함. opt-in overlay의 API 8001 포트는 loopback 전용 개발 테스트; 외부 송신 가능한 네트워크를 사용하므로 운영용 네트워크 정책/egress 방화벽은 TASK-16 필요. 지도 및 SMTP probe도 이 overlay에서 실행. AI 실행은 기존 `--profile ai`와 모델 digest 설정을 추가하고 동일 overlay 사용. 매핑은 AI worker에도 마운트.

## 3. 실제 Provider probe 겸 갱신
`ENABLE_INTEGRATIONS_TEST=true`, `ENABLE_LIVE_REFRESH=true`, 개별 provider 권한 및 키 확인 후 한 종류씩 실행한다(실제 외부 요청 및 DB 쓰기):
```powershell
docker compose -f docker-compose.yml -f docker-compose.live.yml exec -T api python -m scripts.task12_live refresh aed --apply
```
`aed` 대신 `earthquake`, `disaster`, `air`, `alert`, `infection` 사용 가능. air는 `stations`도 함께 승인, 측정소 API 별도 키 필요. 표준데이터 civil은 아래 수동 import. 성공 결과는 등록된 스냅샷 행 수 또는 측정소 성공/전체 개수만 출력하며 실제 최신성, 현장 운영상태, 데이터 정확성 보장 아님. 실패 시 `unavailable` 반환, 실제 응답 계약과 제공기관 쿼터를 검토한다. API 응답 envelope 및 전체 페이지 처리 실증 전 운영 공개 금지. AED 전국 조회의 초기 페이지 크기 1000/상한 150은 실제 서비스 허용 범위 검증 필요; 지진 100/300. 초과 시 일부 데이터로 전체를 대체하지 않고 실패한다. 재난 조회 시작일자 필터와 최근 24시간 필터는 문서 기반, 실제 시각 및 범위 대조 필요. 경보는 당해/전년도 미해제 기록만 조회, 현재 모든 경보를 확정하는 수단이 아니다. RSS는 감염병 관련 제목 선별 및 링크/게시일만; 전체 감염병 유행·발병 현황을 나타내지 않는다.

## 4. 민방위 표준데이터 등록
직접 API 호출 규격 미확인. 공식 전국 표준데이터에서 새 CSV를 확보하여 권리·스키마·기준시각·운영 상태·좌표계 확인. `CIVIL_MANIFEST_TEMPLATE.json`에 실제 열 이름, 활성/비활성 상태값을 채운다. EPSG:4326만 허용; TM 좌표는 원본 CRS 확인 및 검증된 변환을 외부에서 수행하고 원본/변환 이력 별도 보존. 원본이 WGS84인 파일만 이 스크립트에 직접 사용. 최대 50MB, UTF-8-SIG/CP949만 지원. 해시와 전체 스냅샷을 확인하고 비활성 시설 제외, 미확인 상태값은 전체 실패. 실제 시설 개방 여부는 unknown. 파일 기준 시각은 스냅샷 fetched_at으로 보수적으로 사용하므로 D-2 파일은 stale 표시 가능. 최신 파일로 정기 수동 교체.
```powershell
docker compose -f docker-compose.yml -f docker-compose.live.yml exec -T api python -m scripts.task12_live import-civil --csv data/integrations/private/civil.csv --manifest data/integrations/private/civil_manifest.json --apply
```

## 5. API 및 클라이언트 계약
9개 신규 API는 기존 TASK-04 계약 경로/성공 응답 유지. `GET /api/v1/locations/aed?region_code=...`, `GET /api/v1/locations/shelters?region_code=...&disaster_type=earthquake` (또는 civil_defense), `GET /api/v1/regions`, `GET /api/v1/disasters?region_code=...`, `GET /api/v1/air-quality?region_code=...`, `GET /api/v1/infections` 및 좌표 POST 3개. region_code는 승인 매핑에서만 사용. 정밀 위치 조회는 POST `/locations/aed/search`, `/locations/shelters/search`의 JSON coordinates 및 `X-Location-Consent: granted` 필요. `/regions/resolve`는 추가 `X-Third-Party-Location-Consent: granted`와 지도 provider 승인/플래그 필요. 헤더는 사용자의 실제 동의 UI를 대신하지 않음. 거부 시 수동 지역 선택. 정밀 위치는 서버 스냅샷/Redis 키/도구 args에 저장하지 않는다. 지도 provider에는 별도 동의가 있을 때만 전달. AI 도구는 지역코드로 캐시 조회하거나 앱 위치 요청/지도 화면을 연다. AI에 좌표 전달 금지. Android 지도 SDK, 길찾기, 실제 위치 동의 화면은 TASK-15 대상. 거리 값은 Haversine 직선거리 m, 도보 이동시간/경로가 아니다. 복합 대피소 조회에서 두 종류 중 하나가 미확보이면 전체 unavailable, 종류 지정으로 개별 조회.
- `fresh`: 성공 스냅샷 TTL 내. 원본이 현장 최신임을 보장하지 않는다.
- `stale`: 이전 성공 스냅샷이 허용 보관 범위 내에 남아있지만 TTL 초과 또는 후속 요청 실패. 경고 표시 필수.
- `unavailable`: 검수/권한 미설정, DB/매핑/데이터 부재, 만료, 실패 후 빈 데이터 등. 목록은 null; []로 치환 금지. fresh 빈 목록도 조회 범위에 해당하는 기록이 없다는 뜻뿐이며 안전/경보 없음 보장이 아님.
- PM10/PM2.5 수치와 제공기관 1시간 등급은 경보 상태와 독립. 측정 오류/누락은 null. 경보 장애를 정상으로 표시 금지.

## 6. 백그라운드 갱신 및 보관
APScheduler → Celery live queue → 분산 Redis 락/일별 요청 카운터 → HTTPS provider → 기존 `api_cache`/`integration_status` 트랜잭션 upsert. 재시도는 네트워크/5xx 1회, 429/인증 실패/redirect 재시도 금지. timeout connect 2초, read 4초, 응답 바이트 4MB, 스트리밍 8초 검사. 락 1시간, Celery hard deadline 3100초, prefetch 1. DB, broker, Redis 실제 테스트 필요. 프로세스 종료/락 실패/큐 지연 시 즉시 실패 상태 기록이 보장되지 않으므로 TTL도 함께 적용. Redis 재시작 시 카운터 손실 가능(기존 개발 Redis 비영속), 운영은 내구성 있는 quota/제공기관 제한 적용 필요. 모든 provider 일별 한도 기본 1,000회는 개발 설정이며 실제 발급 쿼터가 아님. 전국 데이터 규모 및 경보 전체 페이지 반복 시 한도 소진 가능, 운영 주기 및 증분 수집 검증 필요. 자동 갱신/보관 정책은 문서 및 코드상 설정이며 실제 실행하지 않음. 3일 지난 스냅샷 purge 작업, 서비스별 최대 stale은 코드에서 더 짧게 제한. 미검수 콘텐츠와 계정 공개는 별도 정책으로 유지.

## 7. SMTP 실제 시험 (옵트인)
기존 인증 설정과 메일 서버 TLS/SSL 자격증명을 설정. `ENABLE_AUTH_TEST=true`, `AUTH_TEST_EMAIL_ALLOWLIST`와 동일한 성인 개발자 본인 테스트 주소를 `SMTP_TEST_RECIPIENT`에 입력. 실제 발송 동의한 경우에만 실행.
```powershell
docker compose -f docker-compose.yml -f docker-compose.live.yml exec -T api python -m scripts.task12_live probe-smtp --send
```
성공 출력은 SMTP transport accepted만 의미; 실제 받은 편지함 수신·스팸 분류는 사용자가 확인. 이번 작업에서 설정 없이 실행하여 차단됨. 메일 발송 0건. 인증 관련 기존 테스트와 기능 공개 제한 유지.

## 8. 검증
`python -m pytest -q backend/tests` 및 `python scripts/validate_api_contract.py`. 합성 HTTP payload, in-memory store 및 SQL compile 결과는 실제 API/DB 데이터 성공과 구별한다. 실제 API별 키 승인 후 응답 페이지와 필드, 운영 이용조건, 현장/공식 화면의 데이터 일치, 누락·최신성, 재시도·쿼터·락 및 부하를 검증한다. 실제 데이터가 없는 경우 앱에서 표시 금지.
