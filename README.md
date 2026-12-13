# 하늘빛 도서관 (SkyLibrary) — 신규 프로젝트

## 현재 단계
TASK-17 (부분 완료): 135개 REST 작업 등록, 합성 계정 개인정보 시험/비공개 Debug 배포 검증 기반, RAG 검역 연결, Android 위치 checkpoint, Outbox 및 파일 방어 보완. 운영 공개 금지. 실제 Android APK·PG·AI·공공 API·전문가 승인 미확보.
- [TASK-17 보고서](docs/TASK17_REPORT.md)
- [통합 실행 가이드](docs/integration/TASK17_RUN_GUIDE.md)
- [119개 전수 잔여 점검표](docs/integration/REQUIREMENT_AUDIT.csv)
- [실제 검증 결과](docs/integration/VALIDATION_TASK17.json)
- [다음 TASK-18 프롬프트](docs/NEXT_TASK18_PROMPT.md)

## 문서
- `docs/ORIGINAL_SPEC.md`: 사용자가 제공한 원본 명세서(참고용; 기존 코드 재사용 지시는 아래 기준선에 의해 대체됨)
- `docs/REQUIREMENTS.md`: 신규 개발 확정 기준 및 보완사항
- `docs/REQUIREMENTS_MATRIX.csv`: 기능별 구현·검증·외부 조건·공개 상태
- `docs/IMPLEMENTATION_STATUS.md`: 현재 구현 상태 보고서
- `docs/DEVELOPMENT_PLAN.md`: TASK-02~19 진행 순서
- `docs/EXTERNAL_REQUIREMENTS.md`: 발급/확보 및 의사결정 목록
- `docs/SAFETY_POLICY.md`: 공개 전 안전·개인정보 필수 기준

## TASK-02 설계 문서
- [상세 아키텍처 문서 목록](docs/architecture/README.md)
- [TASK-02 완료 보고서](docs/TASK02_REPORT.md)

## 다음 단계
TASK-18 전체 테스트·전문가 검수·보안 평가 (실환경 및 콘텐츠 확보 필요).

`android/`, `backend/`, `ai/`, `database/`, `data/`, `infrastructure/` 등은 신규 작업용 디렉터리다. database/design에는 상세 DB 설계가 포함된다. 공식 자료도 새로 수집하며 이 ZIP에는 기존 소스나 데이터가 포함되지 않는다.

## TASK-03
- [DB 설계 문서](database/design/README.md)
- [TASK-03 보고서](docs/TASK03_REPORT.md)

## TASK-04
- [REST API 상세 설계](docs/api/README.md)
- [OpenAPI YAML](docs/api/openapi.yaml)
- [TASK-04 보고서](docs/TASK04_REPORT.md)

## TASK-05
- [개발 환경 및 실행 가이드](docs/development/SETUP.md)
- [TASK-05 보고서](docs/TASK05_REPORT.md)
- [검증 결과](docs/development/VALIDATION_TASK05.json)

## TASK-06
- [DB/백엔드 구현 및 검증 가이드](docs/development/TASK06_DB.md)
- [TASK-06 보고서](docs/TASK06_REPORT.md)
- [검증 결과](docs/development/VALIDATION_TASK06.json)

## TASK-07 (개발 인증)
- [TASK-07 보고서](docs/TASK07_REPORT.md)
- [안전한 인증 테스트 실행 절차](docs/development/TASK07_AUTH.md)
- [인증 DB 보조 테이블](docs/development/AUTH_SCHEMA_TASK07.md)
- 기본 비공개; `ENABLE_AUTH_TEST=false`. 격리된 테스트 계정만 사용하고 실제 학생 개인정보를 입력하지 않는다. Alembic head `0003_auth_runtime`. 기존 79개 업무 테이블 + 4개 인증 보조 테이블. Docker/PG/SMTP 실연동 및 공개 운영 미검증.

## TASK-08 (개발 학습 서비스)
- [TASK-08 구현 보고서](docs/TASK08_REPORT.md)
- [학습 기능 개발 실행 가이드](docs/development/TASK08_LEARNING.md)
- [검증 결과](docs/development/VALIDATION_TASK08.json)
- [실행 등록된 API 목록](docs/development/TASK08_RUNTIME_ROUTES.csv)
- Alembic head `0004_learning_runtime`, 기존 79개 업무 + 4개 인증 + 2개 학습 보조 테이블.
- `ENABLE_LEARNING_TEST=false` 기본. Nginx는 health 외 접근 차단. 실제 공개용 콘텐츠 0건. SQLite/HTTP 테스트 성공과 PostgreSQL 실제 실행 미검증을 구분한다.

## TASK-09 (공식 출처 신규 조사 및 비공개 콘텐츠 구축: 부분 완료)
- [TASK-09 보고서](docs/TASK09_REPORT.md)
- [콘텐츠 신규 확보 및 등록 가이드](docs/content/TASK09_CONTENT_GUIDE.md)
- [공식 출처 확인표](docs/content/SOURCE_AUDIT.csv)
- [학년별 콘텐츠 범위](data/candidates/coverage.csv)
- [실제 검증 결과](docs/content/VALIDATION_TASK09.json)
- 공식 원본 첨부 다운로드 실패: 본 ZIP에는 원본과 가공 RAG 없음. 후보 22개, 긴급 연구 후보 15개 모두 비공개. 실제 학생 사용 및 공개 서비스 금지. 검수 전 데이터 및 정답이 포함된 개발자 패키지이므로 공개 저장소나 학생에 배포하지 않는다. 기존 Alembic head/85개 DB 테이블/50개 등록 API 유지.

## TASK-10 (RAG, 개발 전용)
- [보고서](docs/TASK10_REPORT.md)
- [개발 실행·평가 가이드](docs/rag/TASK10_RAG_GUIDE.md)
- [검증 결과](docs/rag/VALIDATION_TASK10.json)
- [다음 TASK-11 프롬프트](docs/NEXT_TASK11_PROMPT.md)
- 원본/실제 임베딩/공개 인덱스 없음. 기본 공개 플래그 false 유지. 새 업무 테이블 및 HTTP 라우트 없음.

## TASK-11 (AI 에이전트, 개발 전용)
- [보고서](docs/TASK11_REPORT.md)
- [개발 및 실행 가이드](docs/agent/TASK11_AGENT_GUIDE.md)
- [검증 결과](docs/agent/VALIDATION_TASK11.json)
- [다음 TASK-12 프롬프트](docs/NEXT_TASK12_PROMPT.md)
- 임시 상태/대화 최대 15분, 공개 플래그 false 유지. 실제 자료와 모델·DB 실연동, 자연어 및 안전성 평가 필요. 긴급 상세 지침은 검수와 seal 없이 실행되지 않음.

## TASK-12 (공공데이터, 개발 전용)
- [보고서](docs/TASK12_REPORT.md)
- [공식 API·파일·SMTP 연결 가이드](docs/integrations/TASK12_LIVE_GUIDE.md)
- [공식 출처/이용조건](docs/integrations/PROVIDER_CATALOG.csv)
- [검증 결과](docs/integrations/VALIDATION_TASK12.json)
- [다음 TASK-13 프롬프트](docs/NEXT_TASK13_PROMPT.md)
- API/RSS 실연동 및 지도 SDK, 실제 공식 매핑 미확보. 새 외부 연동 플래그 기본 false, 기존 미성년자 및 미검수 콘텐츠 공개 금지. 이 ZIP에 실제 키/외부 데이터 없음.

## TASK-13 (긴급 대응 및 오프라인, 개발 전용)
- [보고서](docs/TASK13_REPORT.md), [개발 실행 및 검수 가이드](docs/emergency/TASK13_EMERGENCY_GUIDE.md), [검증 결과](docs/emergency/VALIDATION_TASK13.json), [다음 TASK-14 프롬프트](docs/NEXT_TASK14_PROMPT.md)
- 긴급 기본 화면, 서명 번들 서버와 Android 검증/갱신 기반. 승인본/번들/공개 키/실제 APK 없음. 오프라인 회수 지연 및 실기기·DB 검증 필요. 기존 공개 제한 유지.

## TASK-14 (관리자·카드뉴스, 개발 전용)
- [보고서](docs/TASK14_REPORT.md), [관리자 실행 가이드](docs/admin/TASK14_ADMIN_GUIDE.md), [검증 결과](docs/admin/VALIDATION_TASK14.json), [다음 TASK-15 프롬프트](docs/NEXT_TASK15_PROMPT.md)
- 126/135 작업 등록, DB 0005/87 테이블 설계 코드. 원본·전문가·실DB·외부 서비스·Android 미검증, 공개 제한 유지. RAG 업로드부터 신규 임베딩 연결, 캐시 push 삭제 및 운영용 동시성 보완 필요.

## TASK-15 (Android 및 서버 연결, 개발 전용)
- [보고서](docs/TASK15_REPORT.md), [Android 개발 가이드](docs/mobile/TASK15_ANDROID_GUIDE.md), [검증 결과](docs/mobile/VALIDATION_TASK15.json), [다음 TASK-16 프롬프트](docs/NEXT_TASK16_PROMPT.md)
- 129/135 API 등록. Android 소스 추가, Gradle/SDK 부재로 APK 미생성. 실제 운영 공개 금지, 개인 기록 오프라인 동기화·인앱 임베드·관리자 전용 UI 및 실기기 검증 필요.

## TASK-16 private central staging (not production)
Separate Ubuntu/Docker Compose + host Nginx TLS configuration, service DB grants, encrypted backup/restore drill, monitoring, and isolated model/outbox fixes. Start with [deployment guide](docs/deployment/TASK16_DEPLOY_GUIDE.md) and [report](docs/TASK16_REPORT.md). Do not use public flags or release APK. Actual remote server, certificate, models, Docker, DB, and Android runtime are not verified in this environment. Next: [TASK-17 prompt](docs/NEXT_TASK17_PROMPT.md).

## TASK-18 검증 단계
비공개 개발 상태 유지. [검증 보고서](docs/TASK18_REPORT.md), [테스트 재현 가이드](docs/testing/TASK18_TEST_GUIDE.md), [보안 점검](docs/testing/SECURITY_FINDINGS.md), [전문가 평가 상태](docs/testing/EXPERT_EVALUATION_STATUS.json). 의존성 후보 변경 후 clean 설치 및 재검사 필수. Release NO_GO.

## TASK-19 최종 개발 인계 (NO_GO)
실제 APK는 생성되지 않았다. 운영 공개 및 Release variant는 비활성이다.
- [최종 릴리스 판정](docs/release/RELEASE_GATE_TASK19.md)
- [설치·운영 가이드](docs/release/TASK19_INSTALL_OPERATIONS.md)
- [최종 검증 보고서](docs/TASK19_REPORT.md)
- [119개 요구사항 상태](docs/REQUIREMENTS_MATRIX.csv)

## TASK-20 (PARTIAL / NO_GO)
합성 관리자 복구·인계/개인정보 정리/FCM 검증-only/임베드/외부 길찾기/선택형 재전송/관리자 구조화 폼/다중 RAG staging/비공개 APK 회수 보완. 237 pytest pass, 1 skip; 신규 JVM 12, API 18, 로컬 TLS 12. 135 REST·119 요구사항·12 도구·88 DB 유지. 실제 APK/공개 승인 없음. [보고서](docs/TASK20_REPORT.md), [가이드](docs/completion/TASK20_RUN_GUIDE.md), [다음 TASK-21](docs/NEXT_TASK21_PROMPT.md).

### TASK-21 환경 재현 및 최종 배포 상태
개발 전용 **PARTIAL / NO_GO**. [실행 가이드](docs/environment/TASK21_RUN_GUIDE.md) · [실제 검증 결과](docs/environment/VALIDATION_TASK21.json) · [남은 작업](docs/environment/REMAINING_TASK21.md). Python3.12·Docker·PG·Android SDK 등 설치 미완료; 현재 ZIP에는 APK/운영 키/실제 승인 콘텐츠가 없다.

### TASK-22 공식 콘텐츠 검수 준비
**PARTIAL / NO_GO.** [보고서](docs/TASK22_REPORT.md), [공식 출처 조사](docs/content/task22/SOURCE_AUDIT_TASK22.csv), [비공개 intake 가이드](docs/content/task22/TASK22_CONTENT_GUIDE.md), [실제 검증 결과](docs/content/task22/VALIDATION_TASK22.json), [배포 차단](docs/content/task22/REMAINING_TASK22.md). 실제 원본·권리·전문가 승인·공개 인덱스 0. `python -m scripts.task22_content validate`는 메타데이터와 비공개 상태만 검사한다.

## TASK-23 — PARTIAL / NO_GO
원본·권리 증빙 검사를 관리자 승인 및 RAG 처리·긴급 상세 조회에 통합하고 기본 비활성 예약 재색인을 추가했다. 실제 원본/전문가 승인/APK는 0건. [보고서](docs/TASK23_REPORT.md), [실행 가이드](docs/integration/task23/TASK23_RUN_GUIDE.md), [잔여 작업](docs/integration/task23/REMAINING_TASK23.md). 기존 135개 API 및 119개 요구사항 보존.

## TASK-24 — PARTIAL / NO_GO
최종 공개 금지. 일반 교육·카드 조회에서 현재 권리 증빙을 재검증하고 실패 시 숨긴다. 실제 백엔드 283 pass/1 skip, Kotlin/JVM67, 로컬 TLS12, HTTP120 성공. APK·공식 승인 0. [보고서](docs/TASK24_REPORT.md), [릴리스 판정](docs/release/task24/RELEASE_GATE_TASK24.md), [실행 가이드](docs/release/task24/TASK24_INSTALL_OPERATIONS.md).
