# REST API 상세 규칙 및 설계 결정

## 공통 계약
- HTTPS JSON, UTF-8, `/api/v1` prefix. UUID 문자열, UTC RFC3339 timezone-aware timestamp, 날짜 기준 KST. OpenAPI servers URL은 상대 경로이며 실제 주소가 아니다. 단일 요청 최대 일반 64KiB 제안, 문서 업로드 예외 base64 최대 28MB(원본 최대 20MiB), 실제 byte 길이/해시/MIME 확인. 응답과 로그에 요청 ID만 노출.
- 성공 200/201/202: `{ "success": true, "data": ..., "meta": {"request_id": "uuid", "updated_at": "UTC 또는 null"} }`; 204 본문 없음. 실패는 `success:false,error:{code,message,retryable,fields},meta:{request_id}`. HTTP와 error code 일치, X-Request-ID 헤더; 429 Retry-After(초). 서버 오류·Pydantic 오류는 공통 오류 형식으로 변환, 원문 입력·스택·비밀값은 반환/로그 금지.
- 목록 cursor=서버가 서명한 불투명 커서(필터·주체·정렬·만료에 결합), limit 기본 20 최대 100. 단일 콘텐츠 ID는 논리 contents.id, 세부 저장/채점에는 version_id. GET query는 문자열을 정해진 scalar 타입으로 파싱한 후 DTO strict 검증; 알 수 없는 키·중복 파라미터·비정상 값 거부. JSON은 strict JSON validation; UUID/날짜/시간 문자열 허용, 여분 속성 거부. PATCH는 fields_set로 미전송과 명시 null 구분, 허용 필드만 적용. 관리자 콘텐츠 PATCH는 새 버전 전체 교체이며 expected_version_id 필수, 잘못된 버전은 409.
- OpenAPI의 구조 제약에 표현되지 않는 Pydantic 교차 검증과 DB/권한/게시 조건은 서버 서비스에서 강제한다. `Idempotency-Key`는 충분히 무작위 문자열 16~128자; 사용자+operation+키 해시, canonical body digest를 HMAC 또는 해시로 최소 저장, 24h 초기 TTL. 동일 키/동일 요청은 동일 결과, 상이한 요청 409. 민감 토큰이나 본문을 멱등 기록에 저장하지 않으며 민감 응답의 재생은 단기 보안 저장소 또는 상태 조회로 제한. 인증/계정 삭제 등 토큰/권한 재검증을 먼저 수행. 삭제 요청 수락 시 영수증은 별도 1회 발급, 분실 시 안전한 본인 확인 절차. 로그아웃은 만료된 access token이면 클라이언트 로컬 정리 우선, refresh 폐기는 인증 후 서버가 수행.

## 인증·인가·개인정보
| 코드 | 대상 |
|---|---|
| G | 비회원 공개, 이메일 변경/콘텐츠 신고는 선택적 bearer(변경 인증은 필수) |
| U | 활성 인증 사용자, 자기 자원만; 관리자도 본인 기능만 |
| E | CONTENT_EDITOR |
| R | CONTENT_REVIEWER |
| A | ADMIN 또는 SUPER_ADMIN |
| S | SUPER_ADMIN |
| ER | CONTENT_EDITOR/CONTENT_REVIEWER/ADMIN/SUPER_ADMIN 중 하나 |
| RA | CONTENT_REVIEWER/ADMIN/SUPER_ADMIN 중 하나 |
| I | 사설 인프라 네트워크, 외부 Nginx 접근 금지 |

JWT Bearer 검증(서명 알고리즘 allowlist, iss/aud/sub/exp/nbf/jti, auth_version), DB 활성·권한 상태 재확인. 관리자 기능은 MFA 확인 세션만 허용. 세분화 역할은 상속하지 않는다(ADMIN 자체로 편집/전문 검수 권한 없음). 본인 소유권 또는 허용 범위 검사, 타인 UUID 요청은 존재 숨기도록 404. SUPER_ADMIN 변경은 본인 역할 상승 및 마지막 관리자 제거 금지. 등록 시 사용자 지정 역할 금지. 초대는 일회용, 해시 저장; 초대 수락 후 MFA 등록 완료 전 관리 접근 금지. 첫 SUPER_ADMIN은 운영자 제한 bootstrap 절차(공개 API 없음, TASK-07). TOTP 초기 후보(서버 시드 암호화 저장, 재사용 방지 상태는 단기 저장소, 등록 challenge 임시); 키 관리·복구 검증 필요. Reauth grant는 대상 사용자, 작업, auth_version에 결합, 초기 TTL 5분/1회; admin invite/role/mfa setup은 X-Reauth-Token, 삭제/내보내기는 body. 로그인 비밀번호 정책 원본 최소 8자+대소문자+특수문자 유지, 최대 128자; 아이디 3~64 ASCII 제안, 이메일은 Pydantic 기본 형태 검사+발송 확인. 비밀번호/토큰 평문 DB 저장 금지. 로그인/메일/reset/refresh 요청 제한; check-email은 계정 열거 방지 위해 동일 Ack로 응답하고 확인된 이메일에만 상태 안내, check-id는 제한 공개 또는 운영 정책에 의해 비활성화. verification grant는 이메일/목적/actor에 묶으며 계정쓰기 트랜잭션에서 1회 소비. 메일 검증 코드 5분, 재설정 15분, access 15분, refresh 최대 14일. 서버는 응답 Cache-Control:no-store 적용(인증/기록/위치/AI/관리). 역할/비밀번호 변경시 auth_version 및 토큰 회수. 일반 사용자 개인기록·가입·AI는 적법 조건 및 법적 검토 이전 공개 금지; 정책 동의 API는 법적대리인 동의 필요성을 자동 해결하지 않는다. 나이 인증/보호자 화면 추가하지 않는다. 일반 대화 기록은 저장 승인/설정 동의 후 최대 30일 제안; 미승인 상태는 대화 저장 API 차단. 훈련/퀴즈 비회원은 로컬 기록, 서버 쓰기 불가. 내보내기는 별도 작업, 본인 확인, 암호화 artifact, 단기 1회 토큰, 비밀번호/관리 비밀 미포함. 삭제 요청은 계정 즉시 차단, 토큰 폐기, 비동기 정리, 별도 receipt token으로 최소 상태만 조회. 법적 보관 기간은 TASK-03 정책 및 법적 검토에 따름.

## 콘텐츠 및 학습
- 모든 공개 읽기 및 RAG는 published_content 등 TASK-03 공개 뷰 + 현재 승인·만료·회수·출처 검사. 논리 ID 조회는 현재 승인 버전만. 이전 버전은 기록의 점수 등 최소 필드만 노출, 회수된 문제 텍스트/정답·영상·긴급 안내는 재노출 금지. 공개 퀴즈에는 정답/해설 없음, 제출 후 해당 사용자에게만 공개. 서버가 현재 활성 버전 및 동일 질문/선택지의 소속을 검증, 제출 원자적 채점; 중복 질문/누락/중복 제출 거부. 모의훈련은 동일 버전의 현재 step과 revision 검사; 선택형 또는 자유 입력을 승인 선택지로 매핑(모호하면 선택 요청, raw 메시지 비저장); 종료 step 이후 complete. 점수는 server only.
- 진도는 revision 기반 upsert, 서버가 관측한 재생 heartbeat와 경과시간/영상 길이로 제한, 120초 초과 delta 거부, seek는 watch credit 아님. 완료율 초기 기준 확인된 누적 시청 시간 90% 이상 및 정상 종료(사용자 제안 아닌 설계 가정, TASK-08 검증); 반복 시청 누적 시간은 중복 구간 방지 또는 서버 측 coverage 개선 필요. client 이벤트만으로 실제 시청 보장 불가. 외부 연결은 untrackable 및 progress_percent=null, 클릭 완료 금지. 학년은 사용자 학습 설정이며 법적 연령 아님.
- 편집자는 draft만 생성, 봉인 canonical hash 계산, 이후 수정 대신 새 버전. 검수자는 등록자와 분리, 승인 hash 확인, 전문가 긴급 검수 evidence 및 출처/영상/그래프 검사 후 승인. 관리자 publish는 검수 우회 금지, expected_publication_id(없으면 null)로 CAS, 이전 공개 회수+신규 공개+outbox 원자 처리. 승인 취소/반려/출처 오류 즉시 회수 및 캐시 무효화. DB roles 및 작업 권한은 후속 단계. 관리자 draft detail에서 upload token 반환 금지. RAG 신규 문서는 격리 upload token으로 등록(원본 bytes 보관 정책), 임의 외부 URL fetch는 금지, 공식 수집 allowlist 별도. 카드뉴스 KST 3 슬롯, 미승인 빈 슬롯은 비워두며 생성 성공≠승인.

## 긴급 및 실시간
- `/emergency/*` 인증·AI 작업 큐 없이 동기, DB/모델/망 장애 시 기본 앱 화면 즉시 접근. 서버는 위험 판단/질문 선택 보조만, 승인된 step/question/option 및 source와 action id 반환. fallback은 자유생성 텍스트/프로토콜 ID 없이 앱에 내장된 고정 기본 신고/도움 UI, 실제 신고 자동 실행 금지. 긴급 session token은 임시 최소 구조화 상태를 가리키며 TTL 최대 15분 제안; 정밀 위치·raw 긴급 입력·의료 세부 정보 영구 저장/로그/큐 금지. revision 및 질문/선택지 소속 확인; 불확실한 답은 승인 unknown 전이, 정정 반영, 반복/과도 질문 금지, 즉시 안전 안내 우선. 오프라인 번들은 서명/해시/스키마/버전/만료 및 회수 확인 후 원자 교체, 미승인/만료 시 기본 UI만. 다운로드 payload는 10MiB 원본 제한 제안, 공개키 APK 고정, 서명 개인키 별도 보호; 오프라인 즉시 회수 불가 명시.
- 정밀 위치는 POST `/locations/aed/search`, `/locations/shelters/search`, `/regions/resolve` body만 사용; 기존 GET `/locations/aed`, `/locations/shelters`는 coarse region_code만 허용. 좌표 또는 지역 중 정확히 하나. 위치 동의 및 권한은 Android가 수행, 좌표는 해당 요청 중만 사용; URL, query, 캐시 key, 로그, AI 프롬프트, 작업 큐/DB에 원본 저장 금지. 지도 업체에 위치 전달 조건 및 위탁 검토 필요. 거리 직선 m, 지역 검색에서 거리 null, 시설 이용 가능성 unknown 허용; 대피시설 유형 적합성 검증. `freshness=fresh/stale/unavailable`, 조회 실패는 `items:null`(정상 빈 배열과 구분). stale 데이터에 시각 및 출처 표시. 대기질 측정 농도 등급과 공식 주의보·경보는 독립 상태; alerts null은 경보 없음 아님. 정확한 provider 필드, 인증, TTL·갱신 제한은 TASK-12에서 실문서 및 실제 호출 검증.

## AI와 작업 큐
`POST /ai/chat`에서 동기 위험 gate 먼저 실행. 긴급/모호 고위험이면 200 ChatResult(emergency_redirect, answer=null, 승인된 UI action) 반환, 일반 AI는 202 AIJob 등록 → GET job 조회 → 결과/취소. 앱은 서버와 별개 긴급 버튼 유지. 개인 대화 저장이 허용된 경우 conversation_id, 아니면 임시 context_token(최대 15분, 민감 최소화·정책 승인 후만), 둘 동시 입력 불가. job DB/outbox/Redis 메시지에는 raw 텍스트가 아니라 제한된 참조 ID만 저장; 필요한 비긴급 입력은 암호화된 별도 단기 메모리/TTL 저장소에 두고 결과 수신/만료시 삭제; Redis 영속 저장·백업에서 제외하는 별도 구성 필요. 긴급/위치 raw 데이터는 이 경로에도 넣지 않는다. 비동기 작업 생성 및 outbox는 동일 트랜잭션, worker at-least-once 멱등, deadline·권한·취소 확인, 늦은 응답 폐기, 공개 직전 근거 회수 검사. 폴링 1~3초 backoff, 429/503 준수; 긴급 안내에는 폴링 사용 금지. RAG 교육 답변은 실제 검색한 citation 필수, 근거 부재시 abstain. JSON DTO 검증은 의료 안전성·근거 검증을 대체하지 않는다.

## 운영 및 후속 검증
`/health` 최소 생존, `/ready` private readiness; 상세 상태 관리자 MFA. API 계약은 고정하되 실제 호환성/성능/보안·콘텐츠 검수는 미검증. API client 생성과 FastAPI 라우팅은 TASK-05/06, PostgreSQL DDL/ORM 및 role 설정은 후속, SMTP/지도/공공 API/GPU/서버/도메인·서명키 실연동은 필요 조건 확보 후. 권한별 integration test, 타인 ID, 만료/회수, 경쟁 요청, schema 오류, prompt injection, 위치·비밀 로그 검사를 TASK-18 이전까지 단계별 수행.
