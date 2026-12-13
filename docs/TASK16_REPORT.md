# TASK-16 중앙 서버 개발·스테이징 구성

**상태 PARTIAL. 원격 호스트 개통 및 공개 운영 없음.**

TASK-15 ZIP의 기존 신규 코드만 사용했다. 독립 Compose는 PostgreSQL16/pgvector, bootstrap, migrate(0005_admin_runtime), grants, Redis, API, 선택 Ollama/AI Worker/content Worker/live Worker/scheduler 11개 서비스로 구성한다. Host nginx가 loopback API로 프록시하고, 실제 TLS 인증서와 명시적 tester/admin CIDR가 필요하다. 모든 공개 플래그와 Android Release 차단 유지. Docker socket과 DB/Redis/Ollama 호스트 포트는 노출하지 않는다. 공식 자료 0 승인, 실제 공개 콘텐츠 0, APK 0. 사용자는 최종 승인된 중앙 HTTPS APK만 설치하는 구조이지만 현재 비공개 테스트 구성이며 실제 접속 가능 서버가 아니다.

## 코드 변경
- `infrastructure/staging/compose.yml`: 별도 네트워크/서비스/볼륨/재시작/healthcheck/log rotation, 선택 GPU·API egress override.
- `scripts/task16_stage.py`: 별도 외부 디렉터리 신규 생성, 역할별 무작위 비밀값, 덮어쓰기 거부, Nginx TLS+IP allowlist 설정 생성. TLS 개인키/실제 인증서/실제 API key는 생성하지 않음(시험용 일회 인증서는 테스트 내부에서만 사용·삭제).
- `roles.sql`/`grants.sql`/`verify_db.sh`: owner vs runtime 로그인 분리, CREATE/superuser 제한, worker별 ACL, selected DB grant probe. API는 모놀리스에 필요한 넓은 DML, worker users SELECT는 기존 전체 행 조회로 인한 민감 필드 최소화 후속 작업, RLS/백업 전용 계정 미완료.
- `monitor.sh`, systemd 예시: health/ready/서비스 상태/CPU/RAM/disk/GPU 샘플, crash 재시작 설정; alert 및 unhealthy 자동 복구 미완료.
- `backup.sh`, `restore_drill.sh`, `task16_restore_files.py`: maintenance 쓰기 중지, pg_dump custom, tar source/mapping, SHA256, GPG 수신자 암호화, 안전 archive unpack, 신규 격리 프로젝트 복원 전용. 비밀 복구 키는 별도 금고 필요, Redis/processed 미백업, 실제 DB 복원 및 정기 타이머 미실행. 롤백은 검증된 백업/이전 이미지로 별도 환경을 만들고 검증 후 upstream 전환(절차, 미실행).
- `admin_jobs.py`: AI quiz claim→commit→Ollama inference→새 transaction에서 승인/권한/근거 재검증→초안 저장. 중간 실패/기한/근거 변경 시 안전 거부. 장기 DB advisory lock을 모델 추론 동안 유지하지 않는다. PostgreSQL 실제 동시성, worker crash 후 작업 recovery는 미검증(기한 이후 poll 만료 처리).
- `agent/state.py` + outbox: Redis namespace epoch 랜덤 회전, 기존 암호화 상태 논리적 무효화, 실패 시 이벤트 미확정 및 30초 후 재시도. DB publication 검사 계속 유지. 임시 일반 AI 및 긴급 세션을 함께 초기화하는 보수적 정책(긴급 기본 도움은 계속 가능). 구 namespace의 물리 데이터는 TTL(최대 15분)까지 남을 수 있음. 동시성·실Redis 미검증, 외부/Android 캐시 즉시 삭제 불가.
- `staging.yml`: manual disposable CI smoke, 실행 안 함.

## 검증 범위
실제 수행: Python 181 통과, 1 skip(LangGraph), 기존 135 설계/12 tools 계약 18개 검사, 129 실제 REST method/path/status 일치, PostgreSQL offline Alembic SQL 생성(0005), 로컬 Nginx 1.26.3 + Uvicorn + 임시 TLS 인증서로 12개 검사, GPG 합성 파일 암호화/복호화·해시·안전 추출, Kotlin JVM 20+27 및 18 Kotlin 파일 문법 검사, YAML/AST/shell syntax, 요구사항 및 ZIP 검증. SQLite 합성 fixture로 quiz claim commit 및 변경 근거 차단, outbox retry/ack, Redis namespace 모의 검증. 실제 pg_dump/restore는 실행하지 않음.

미검증: Docker/Compose CLI, PostgreSQL/psycopg/pgvector, Redis/Celery/APScheduler, 실제 Ollama/Qwen/BGE-M3/LangGraph, 외부 API/RSS/SMTP, Ubuntu 원격 환경/실 DNS/신뢰 CA/방화벽/외부 접속/백업·복원·롤백, 호스트 부하/성능, CI, Android Gradle/SDK/Media3/Kakao/Room/WorkManager/실기기/APK, 공식 원본/이용허가/전문가 검수 및 미성년자 법적 요건. 이미지 digest, dependency transitive lock 및 vulnerability scan 미완료. Nginx 접근 제한은 loopback 시험으로만 확인. 서비스별 실DB 권한 및 네트워크 격리/port publish는 실제 Docker에서 검증해야 한다.

## 이월 항목
기존 6개 미등록 API(app_release, export, export_status, export_download, notification_register, notification_revoke) 유지. `/app/version`은 승인 APK 없음으로 404. 실제 등록 및 조회는 검증된 signed release 승인 후, export는 재인증·암호화·일회용·파기, notification은 FCM/적법한 동의 준비 후 구현. 개인 기록 오프라인 sync, 내부 임베드/지도 길찾기/전용 관리자 UI, 신규 RAG 자동 임베딩, 공식 콘텐츠 원본 및 실 모델 검증, 캐시 회수 동시성, CI 및 실제 운영 보안 검증 필요. 배포 플래그, 연령 인증/보호자 승인 UI 변경 없음.

## 상태표
119개 유지. MISSING 16→10, PARTIAL 99→105, IMPLEMENTED 4, VERIFIED 0. 변경: EDU-12(기존 AI 퀴즈 초안 작업 및 잠금 분리), SEC-07(로그/암호화 backup 기반), OPS-01(중앙 구성 코드), OPS-06(모니터/재시작), OPS-07(백업·복원), REL-06(운영 가이드). 외부 조건과 완료 기준, 전체 검증 상태 NOT_TESTED 119개 및 비공개 상태 유지. 16/19 산출물 작성, 109/119 착수, 4/119 구현, 0/119 전체 검증 완료.

[설치/복구 가이드](deployment/TASK16_DEPLOY_GUIDE.md) · [실제 검증 JSON](deployment/VALIDATION_TASK16.json) · [다음 TASK](NEXT_TASK17_PROMPT.md)
