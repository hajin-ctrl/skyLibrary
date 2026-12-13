# TASK-14 카드뉴스 및 관리자 기능 구현 보고서

상태: PARTIAL. 신규 개발 TASK13을 기반으로 통합, 과거 프로젝트 자료 재사용 없음. 운영 공개 플래그는 계속 false. 실제 승인 콘텐츠/공개 카드/서명 번들/공개 인덱스 0건 (배포본에 포함된 실제 승인 데이터 기준; 운영 DB 조사 결과가 아님).

## 구현 범위

- 6종 관리자 콘텐츠 목록/상세/등록/새 버전 수정/archive 30개 작업, 추가 관리 작업 22개 및 카드뉴스 조회 2개, 총 신규 54개 REST operation. 135개 기존 계약 중 등록 126개. 등록은 기능 완료/실연동 검증과 동일하지 않음.
- RBAC/MFA, 재인증/세션 상태 확인, 3자 승인 분리, 원본 SHA256 및 수집일/유효기간/출처 이용허가 증빙, 봉인·검수·공개, 회수/버전 전환 및 감사로그. 긴급 지침 canonical seal 및 증빙 검증, required_facts와 aliases 저장 호환, 별도 신뢰 환경의 서명 작업 CLI. 실제 전문 자격·허가는 수동 확인 필요.
- RAG 격리 업로드, 기존 TASK10 staging 채택, 원본/벡터/manifest 일치 검사, 별도 RAG 이용권 증빙, 평가 기록 검증, 승인 및 활성 인덱스 전환, 회수시 retire. 신규 업로드에서 자동 staging까지 연결은 아직 미완료.
- KST 06:00 하루 최대 3개 초안 카드, 승인 원문 추출형, 자료 부족 CONTENT_SHORTAGE, 유일 슬롯 및 outbox dedupe. Ollama 퀴즈 신규 초안 생성 코드. 자동 검수/공개 없음.
- PostgreSQL 트랜잭션 기반 관리 잠금, outbox 작업/상태, 읽기 시 DB 공개 조건 재검증, 보수적인 운영 상태 조회. `0005_admin_runtime` 보조 2테이블, 총 87개 DB 모델, 기존 85개 및 기존 135개 계약 유지. 신규 migration의 강화된 published_content view는 실제 DB 실행 미검증.

## 검증

- 전체 pytest 170 pass, 1 skip, 실패 0 (기존 160 + 신규 10). 신규 테스트는 합성 SQLite, 실제 MFA 의존성 일부 모의. 신규 PostgreSQL view 자체의 실행과 행 잠금은 미검증.
- 기존 정적 API 계약 18/18, 등록된 126개 operation의 method/path/status 일치 검사 통과. 전체 135개 설계 보존. PostgreSQL offline Alembic SQL 생성 성공, 실행 아님.
- Uvicorn 실제 HTTP 기본 정책 8개 검사 통과: health 200, ready 503, admin/videos 403, admin/system/status 403, card-news 403, emergency/scenarios 200, emergency/offline-version 200, emergency/offline-bundle 404. 실제 승인 콘텐츠 공개 시험 아님.

## 미검증 및 보완

PostgreSQL 0005 적용/롤백, 새 view 및 advisory lock 동시성, Redis/Celery/APScheduler 실연동, Ollama 및 BGE-M3, 실제 원본/출처 허가/전문가 승인, 실제 RAG 평가 및 인덱스 활성화, 서명 발급 작업의 실DB 검증, Android와 운영 배포 미검증. 회수시 DB 읽기 차단과 outbox 무효화 기록만 제공하며 실제 외부 캐시 push 삭제 미구현. 오프라인 즉시 회수 불가. 퀴즈 생성 I/O 중 관리 잠금 보유: 운영 전에 잠금 분리 필요. reindex는 이전 승인 임베딩 재사용만 지원, 회수 자료 제외 재구축 자동화 및 업로드→신규 임베딩 연결 미완료. 카드 자동 생성은 추출형이며 자동 승인/공개하지 않음. 감사 로그는 성공 변경 중심으로 전후 snapshot, 실패 이벤트 및 운영 종합 건강 점검 미완료. 출처 재승인 및 서명 대기 만료 정리 자동화 미완료. 관리자 Android 화면 TASK15. 공개 금지 플래그 유지.

미등록 9개 operation: app_release, app_config, app_version, report, export, export_download, export_status, notification_revoke, notification_register. 기존 계약은 유지.

## 요구사항

119개: MISSING 21, PARTIAL 94, IMPLEMENTED 4, VERIFIED 0. NEWS-01~04 및 ADM-05를 PARTIAL로 변경. 모든 전체 기능 검증 상태 NOT_TESTED 유지. 14/19 단계 산출물 작성(73.7%), 98/119 개발 착수(82.4%), 전체 구현 4/119(3.4%). 실제 서비스 완성률과 구분.

[실행 가이드](admin/TASK14_ADMIN_GUIDE.md) · [검증 결과](admin/VALIDATION_TASK14.json) · [요구사항](REQUIREMENTS_MATRIX.csv) · [다음 프롬프트](NEXT_TASK15_PROMPT.md)
