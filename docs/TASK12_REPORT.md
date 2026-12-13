# TASK-12 외부 공공데이터 연동 보고서

기준: SkyLibrary_New_TASK11.zip, 2026-12-13 KST. 상태 **PARTIAL**. 이전 프로젝트 자료 재사용 없음. 공식 페이지와 기술 문서에 근거한 신규 provider 코드, 기존 계약 및 DB 구조에 통합. 실제 인증된 provider 응답 및 외부 데이터 수신 0건. SMTP 발송 0건. 실제 지역/측정소 매핑 및 민방위 원본 파일 0건. 승인 및 운영 공개 0건.

## 구현
- provider 9종: AED, 지진 옥외 대피, 민방위 CSV, 긴급재난문자, 측정소 정보, 대기질, 경보, 질병관리청 RSS, 카카오 지역변환. 실제 API/파일 이용 전 권리 및 호출 스키마 확인 필요. 출처·조건·요청 필드·URL·TTL·한계는 `integrations/PROVIDER_CATALOG.csv`. 구 API 대신 긴급재난문자 신규 API 채택. 공급자 안내문은 확인했지만 실제 계약 envelope나 전수 수집을 입증하지 않음.
- 고정 HTTPS endpoint, TLS 검증, 환경변수 SecretStr, redirect 금지, timeout/응답 크기, 5xx/네트워크 한정 1회 재시도, Redis 일별 쿼터/락, 페이지 중복 및 불완전 결과 거부, 스냅샷 트랜잭션 upsert, 상태별 응답. 기존 `api_cache`, `integration_status` 활용, 신규 DB 테이블/마이그레이션 없음(85개, head 0004_learning_runtime 유지). 로컬 운영자가 공급자별 권리 검토 후에만 활성화. 실측 수치나 시설을 가짜로 채우지 않음.
- 9개 기존 계약 REST 작업 실제 라우팅 추가: AED 및 대피시설 GET/POST, 지역 목록/변환, 재난, 대기질, 감염병. 전체 68/135개. 기존 OpenAPI/Pydantic 계약 135개, 12개 AI 도구 계약 보존. 다섯 live tool handler 연결, 승인 스냅샷 기반 응답만 결정적으로 반환; 외부 데이터는 모델에게 다시 입력하지 않음. 정밀 위치는 AI args/저장소에 넣지 않고 UI 동의 경로로 분리. 일반 AI 원문에서 일부 좌표 패턴 차단, 모든 자유문자열 개인정보 검출을 보장하지 않음.
- AED 직선거리, 지역별 검색, 대피소 유형 분리, 가용상태 unknown 및 원본 시각. 운영시간 미확인(null). 민방위 수동 파일 해시·CRS·상태 검증; 공식 파일 및 직접 API 규격 미확인. 전체 자료 미확보 시 unavailable. 수동 지역은 검수 JSON과 해시 필수. 에어코리아 측정소 이름·주소 대조, PM10/PM2.5/1h grade/경보 독립 처리. 감염병 RSS는 제목/링크/게시일만, 발생 통계 아님. 지도 SDK 및 도보 경로는 TASK-15, 지역 변환만 서버에서 조건부 지원. 카카오 API에 위치 전송은 양쪽 동의 및 개발 opt-in 필요.
- 개발용 별도 live worker 및 APScheduler 갱신, SMTP 명시적 본인 테스트 발송 명령. DB/Redis/Celery/Docker/SMTP 실연동 미검증. Redis 비영속 카운터, 단일 갱신 큐 지연·전국 수집 용량, 제공기관 쿼터 등 운영 검증 필요. API 조회 포트 loopback 전용; 미성년자 실제 서비스 공개, 미검수 교육 및 RAG 공개 플래그는 그대로 false.

## 검증 결과 (실제 수행)
- Python 3.13.5 환경에서 pytest 전체 **128 passed, 1 skipped**, 이전 106 + 신규 22. 기존 회귀 테스트의 등록 route count 59→68 갱신, 경로/method/status 대조 유지. 합성 HTTP 및 저장소 대역, SQLAlchemy PostgreSQL 방언 upsert 컴파일; 실제 DB/외부 API 성공 아님.
- 기존 정적 API 계약 검사 18/18, 135 작업/109 경로/279 스키마/12 도구, 예시 11개 및 부정 13개. OpenAPI 계약 수정 없음. Docker YAML 파싱만 수행.
- 실제 Uvicorn localhost: health 200, ready 503, AED/재난/대기질/감염병 기본 비활성 403. TestClient에서 개발 gate 활성 + 합성 empty store는 unavailable/null, 동의 누락 403, 유효 지역/위치 거리, 페이지, 중복, 외부 redirect/오류/429, stale 빈 결과 차단 검증.
- SMTP 명령을 설정 없는 환경에서 호출하여 차단 확인. 전송은 시도되지 않음. official RSS/민방위 파일 브라우저 확인 실패; 실제 서비스 데이터 미수신. 공식 페이지 최신성: AED 등록 수정 2026-07-15, AirKorea 측정소/경보 수정 2026-06-30, 재난문자 페이지 수정 2025-06-23(포털 시간범위 표시와 실시간 안내 상이). 확인 시점 페이지 정보이며 최신 버전 또는 가용성 보장 아님.

## 제한 및 남은 작업
실제 PostgreSQL, pgvector, psycopg, Docker, Redis, Celery, Ollama, LangGraph 실행 환경 부재. 발급 키·SMTP 계정·실제 지역/측정소 데이터 없음. 모든 신규 제공기관 및 개발 플래그 기본 비활성. provider별 실제 라이선스와 변환/캐시/표시 허가, 민방위 실파일/직접 API, 실제 RSS feed 수신, 인증된 payload 구조/페이지/쿼터 검증, 최신 행정구역/권역 매핑, AED 운영시간과 안정 ID, 경보 현재 상태 완전성, Android 지도/동의/팝업·길찾기, 실제 메일 수신, 부하/동시성 및 운영 개인정보 보호/보안 검증 필요. 사이트 접근 실패는 데이터 부재를 뜻하지 않음. 기존 TASK-09~11의 공식 원문/전문가/실제 모델 미검증 역시 유지. 장애/지연 시 no-alert 또는 no-disaster라고 안내하지 않는다. 본 코드가 실제 긴급 대응 시스템 안전성을 입증하는 것은 아님.

## 상태표
119개 보존. MISSING 39→29, PARTIAL 76→86, IMPLEMENTED 4 유지, VERIFIED 0. EXT-01~10만 MISSING→PARTIAL. 전체 검증 NOT_TESTED 119, 외부 조건 및 공개 상태 원래대로. TASK 산출물 12/19; 전체 완성 4/119, 개발 착수 90/119. 다음 TASK-13.
