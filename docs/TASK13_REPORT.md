# TASK-13 긴급 대응 및 오프라인 기반 구현 보고서

기준: SkyLibrary_New_TASK12.zip, 2026-12-13 KST. 상태 **PARTIAL**. 기존 신규 프로젝트의 119개 요구사항·85개 DB 테이블 및 Alembic head `0004_learning_runtime`·135개 REST/12개 AI 도구 계약 유지. 이전 구 프로젝트 자료 재사용 없음. 실제 공식 원본/이용허가/전문가 승인/공개 프로토콜/서명 배포 번들 0건. 개발용 코드만 제공, APK 미생성.

## 구현 사항
- 게스트 기본 도움 화면: 앱 시작 즉시 119/112 ACTION_DIAL 버튼 및 성인 도움 요청. 앱이 전화를 자동으로 걸지 않으며 CALL_PHONE/GPS 권한 미추가. 인터넷 또는 계정·DB·AI 상태와 별개. 실제 통화 가능성은 기기/통신망에 의존.
- 승인 프로토콜 gate 강화: 기존 공개 view + 최신 승인·seal·회수·만료·공식 출처 검사, 독립 검수자, 이용권리 및 전문가 검수 구조화 증빙 필수, 만료일 필수. 제목·상황코드까지 seal에 포함. 새 그래프의 순환/도달 불가/누락 분기/금지 행동 검사. 기존 상태 머신 질문 우선순위·확인 사실·모름·정정·revision 유지. 충돌 입력은 fallback. 상세 데이터는 전문가 검수 후에만 사용. 운영자 증빙의 실제 진위 확인 및 관리자 workflow는 TASK-14 필요.
- guest REST 4개 신규: scenarios, scenarios/{id}, offline-version, offline-bundle. 총 72/135개. 상세 GET은 승인 메타데이터 및 안전 fallback, 세션은 analyze에서 생성. 실제 긴급 API는 모델/AI queue 비의존. 비활성·오류·회수 시 자료 없는 안전 경로. DB 정지시 최악 지연 미측정.
- 오프라인 번들: 기존 DB 테이블 재사용, ECDSA P-256 SHA-256 서명·내용 해시·버전·키 ID·만료·앱 최소 버전 검증, 20개 프로토콜/512KB 제한, 기본 6h 최대 24h(멤버 만료 이내), 최신 유효성 실패시 과거 번들 자동 복귀 금지. 개발 로컬 CLI 암호화 개인키 생성/발급/회수/상태. API 프로세스는 공개키만 사용. 승인본·실제 키 없음. 관리자 RBAC/MFA 감사 및 signer 운영 분리는 TASK-14/16 후속. PostgreSQL 실제 트랜잭션·row lock 미검증.
- Android Compose 기본 화면 및 Room/WorkManager 갱신, 단일 행 atomic replace, 고정 공개키·SHA-256·ECDSA 및 monotonic floor, 회수 시 상세 제거, 같은 부팅 세션 clock anchor, 재부팅 후 온라인 갱신 전 상세 중단, 정정/중복 클릭/로컬 선택 분기. 사용자 응답 및 정밀 위치 미저장. Android의 온라인 자연어 세션 UI는 후속; 이번 화면은 signed bundle 로컬 분기만 제공. WorkManager 15분은 보장된 시간 아님. 오프라인 회수 즉시 확인 불가, 루팅/재설치·DB 복원 롤백 절대 방지 불가. 승인 없이 내장한 상세 지침 없음.
- TASK-12 지역 수동 조회/AED/민방위 및 지진대피/재난정보 상태 표시와 시설 위치 외부 geo 지도 Intent 연결. 서버 제공 데이터 없으면 조회 불가, 빈 결과 안전 보장 안 함. GPS/지도 SDK/도보 거리 미구현 및 실연동 미확인. 개발 Nginx guest 경로만 allowlist, 5r/s 초기 제한 설정. 실제 Nginx 실행 미검증. 미성년자 계정 및 모든 운영 공개 플래그 유지(false).

## 실제 검증
- Python 3.13.5 pytest: **160 passed, 1 skipped, 0 failed** (기존 128 + 신규 32; LangGraph 의존 1개 skip). 새 crypto 서명/변조/키/만료/버전/회수/승인 증빙 및 graph/revision, synthetic DB repository 대역 발급, 기본 guest REST, DB 장애 대역을 검사. 실제 PostgreSQL/Redis 검증 아님.
- 기존 API 계약 18/18 통과(135 operations, 109 paths, 279 schemas, 12 tools), 런타임 등록 72개 method/path/status 대조. 기존 `jsonschema.RefResolver` deprecation 경고 유지.
- 실제 Uvicorn localhost 10개 요청 검사 통과: health 200, ready 503, scenarios 200 empty, detail 404, offline-version 200 null, offline-bundle 404, analyze/respond 200 fallback, AED/disaster 403. 실제 외부 API/DB를 호출한 결과 아님.
- Kotlin/JVM 1.9.0 + JRE21: Python에서 만든 ECDSA 서명의 실제 JVM 교차 검증 및 pure Kotlin 합성 상태 머신 **20개 검사 통과**. Android Kotlin 2.1.21/Gradle, Android JSON·Room·WorkManager·Compose/Intent 통합 검증은 별도.

## 미검증 및 결정 사항
공식 자료·권리·전문가/실제 승인 데이터 미확보. 실제 DB/Redis, 서명키 운영·키 회전, 발행/회수 경합, Docker/Nginx, Android Gradle SDK·APK·실기기, 지도 SDK·실제 공급자·위치 동의 UI, 임상 안전성/긴급 탐지 평가, 지연·접근성, 개인정보 검토 미완료. TASK-14에서 기존 EmergencyDraft.required_facts list와 DB required_facts object/alias 표현의 호환 매핑 및 seal 생성/검수·공개 시스템을 정합화해야 함. 기본 6h/최대24h, 최소 앱 13, 재부팅 후 온라인 갱신 필수, 로컬 키발급 선택은 초기 안전 설계 결정이며 실제 정책/운영 검증 후 확정. 공식 전문가 검수 없이 공개하지 않는다.

## 상태표
MISSING 29→26, PARTIAL 86→89, IMPLEMENTED 4 유지, 전체 기능 VERIFIED 0/119. EMG-07, EMG-08, APP-02를 부분 구현으로 변경. 모든 119개 전체 검증 NOT_TESTED, 실제 공개 0. TASK-13 산출물 작성 13/19, 기능 개발 착수 93/119, 전체 구현 완료 4/119. 다음 TASK-14. 상세 문서 `emergency/TASK13_EMERGENCY_GUIDE.md`, `emergency/VALIDATION_TASK13.json`.
