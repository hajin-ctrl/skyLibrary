# TASK-01 신규 프로젝트 구현 상태 보고서

기준일: 2026-12-12 (KST)

분석 방식: 사용자 요청에 따라 기존 프로젝트 분석은 중단하고 신규 개발 기준선을 생성했다. 이전 버전 소스·데이터를 읽어 가져오거나 복사하지 않았다. 코드 기능 구현, API 호출, 모델 실행, DB 생성, APK 빌드/테스트, 콘텐츠 검수는 이번 단계에서 수행하지 않았다.

## 상태 집계 (초기 기능 묶음 기준)

| 영역 | 요구사항 묶음 | MISSING | 검증 완료 |
|---|---:|---:|---:|
| 인증·사용자 | 9 | 9 | 0 |
| 안전교육 | 12 | 12 | 0 |
| RAG | 11 | 11 | 0 |
| AI 에이전트 | 10 | 10 | 0 |
| 긴급 대응 | 11 | 11 | 0 |
| 모의훈련 | 6 | 6 | 0 |
| 공공데이터·지도 | 10 | 10 | 0 |
| 카드뉴스 | 4 | 4 | 0 |
| 관리자 | 6 | 6 | 0 |
| Android | 10 | 10 | 0 |
| DB·백엔드 기반 | 8 | 8 | 0 |
| 보안·개인정보 | 7 | 7 | 0 |
| 서버·운영 | 9 | 9 | 0 |
| 검증·APK 배포 | 6 | 6 | 0 |
| 합계 | 119 | 119 | 0 |


기능 묶음은 개발 관리용 기준이며 원본 모든 세부 문장의 개수와 같지 않다. MISSING은 오류나 이전 버전의 결함을 의미하지 않고 신규 구현 전 상태를 의미한다.

## TASK-01 산출물
- 원본 명세서 보존 및 신규 요구사항 기준선 작성
- 기능별 추적표 생성, 초기 코드 상태 MISSING 및 검증 NOT_TESTED 표시
- 외부 조건과 공개 안전 정책 문서화
- 신규 개발 빈 디렉터리 구조 및 Git 제외 설정 작성

## 현재 차단/미확인 항목
서버/GPU, 도메인, 공공 API 인증 정보, 지도/메일 서비스, 실제 공식 자료, 검수 담당자, 개인정보 처리 조건, APK 서명 및 실기기. 계정 보유 여부가 확인되지 않아 실제 BLOCKED 상태로 확정하지 않았다. 개발 중 해당 조건이 필요한 시점에 미충족이면 BLOCKED로 표시한다.

## TASK-01 완료 조건
기준선/추적표/안전 정책/외부 조건 목록 및 다음 단계 확정. 이번 단계 문서 및 초기 구조 생성 완료. 실제 앱·서비스의 구현 및 검증 완료를 의미하지 않는다.

## 다음 작업
TASK-02: 세부 시스템 구성, 서비스 경계, AI·긴급 분기, 장애 경로, 권한·개인정보 정책, 기술 선택, 요구사항 추적 및 수용 조건 상세화.

## TASK-02 갱신 (2026-12-12)
상세 아키텍처 설계 문서 통합 완료. [보고서](TASK02_REPORT.md), [설계 문서](architecture/README.md). 기능 코드 119개 MISSING, 검증 119개 NOT_TESTED, 공개 0 유지. TASK-03이 다음 단계이다.

## TASK-03 갱신 (2026-12-12)
79개 테이블 상세 설계, ERD, SQL 초안, 보관·삭제 정책 작성. 실제 DB 및 ORM 구현/검증 없음. 119개 MISSING, 119개 NOT_TESTED, 공개 0 유지. 다음 TASK-04. [보고서](TASK03_REPORT.md).

## TASK-04 갱신 (2026-12-12)
REST API 및 내부 도구 계약 설계 완료. 135개 REST 작업, 109개 경로, 279개 OpenAPI 스키마, 12개 내부 도구 계약. Pydantic DTO 정적 검증 수행. 실제 서비스 미구현, 119개 MISSING, 119개 NOT_TESTED, 공개 0 유지. [보고서](TASK04_REPORT.md), [API 설계](api/README.md). 다음 TASK-05.

## TASK-05 갱신 (2026-12-12)
개발 기반 코드/구성 추가. 현재 119개 중 MISSING 105, PARTIAL 14, IMPLEMENTED 0, 전체 기능 VERIFIED 0; 기능 전체 검증 상태는 모두 NOT_TESTED. 기반 HTTP/단위·계약 검증은 별도 보고서에 기록. 실제 운영 공개 0. 다음 TASK-06. [보고서](TASK05_REPORT.md), [개발 환경 가이드](development/SETUP.md).

## TASK-06 갱신 (2026-12-12)
79개 ORM 매핑, 업무 스키마 Alembic revision, 초기 seed, repository/service/트랜잭션, 개발 내부 API, 공통 오류·인가 기반 추가. MISSING 98, PARTIAL 20, IMPLEMENTED 1; 전체 기능 검증 상태 119개 NOT_TESTED, 공개 0. PostgreSQL 실제 적용·pgvector 실행 미검증. [보고서](TASK06_REPORT.md), [가이드](development/TASK06_DB.md). 다음 TASK-07.

## TASK-07 갱신 (2026-12-12)
개발 전용 회원가입·이메일 OTP·Argon2id·JWT/refresh 회전 및 재사용 감지·RBAC/MFA·사용자 정보·탈퇴 기반, 28개 인증 라우트, 4개 보조 테이블 추가. 119개 MISSING 86, PARTIAL 29, IMPLEMENTED 4; 전체 기능 NOT_TESTED 119, 공개 0. 단위·SQLite 및 HTTP 테스트 24개 통과, API 정적 계약 18개 통과. PostgreSQL 및 SMTP 실제 연동과 운영 공개 미검증. [보고서](TASK07_REPORT.md), [가이드](development/TASK07_AUTH.md). 다음 TASK-08.

## TASK-08 갱신 (2026-12-12)
19개 교육·퀴즈·모의훈련 라우트 추가(기존 학년 참조 포함 해당 영역 총 20개, 전체 등록 50개). 승인 기반 카탈로그, 시청 구간·진도, 퀴즈 채점·오답, 훈련 분기·기록, 버전·소유권·멱등 저장 구현. 학습 보조 테이블 2개 추가. 119개 MISSING 70, PARTIAL 45, IMPLEMENTED 4, 전체 기능 검증 NOT_TESTED 119, 공개 0 유지. 백엔드 회귀 테스트 32개(신규 8개) 및 설계 계약 18개 통과. PostgreSQL 실제 실행, 콘텐츠/Android/LLM/운영 공개 미검증. [보고서](TASK08_REPORT.md), [가이드](development/TASK08_LEARNING.md). 다음 TASK-09.

## TASK-09 갱신 (2026-12-12)
신규 공식 출처 메타데이터 26행(고유 기관+URL 22), 영상 외부링크 후보 12건, 5학년군 퀴즈 초안 10문항, 선택형 모의훈련 5건, 긴급 연구 후보 15건. 원본 첨부 다운로드 실패 및 개별 이용조건 미확정으로 전체 공식 세부 분류/원본 자료 수집 미완료. 대분류 후보 35 및 하위 분류 힌트 16은 파일에만 보관. 신규 전처리·검수 전단계·DB 초안 등록 CLI 및 검증 테스트 작성. 미검수 공개 0, 공식 원본 파일 0, 공개 RAG 0. 실제 PostgreSQL 미검증. 119개 MISSING 63, PARTIAL 52, IMPLEMENTED 4; 전체 NOT_TESTED 119. 기존 API/DB 스키마 및 공개 제한 유지. [보고서](TASK09_REPORT.md), [가이드](content/TASK09_CONTENT_GUIDE.md). TASK-10 진행 전 원본 및 권리 확보가 필요하다.

## TASK-10 갱신
청킹 및 실제 Ollama BGE-M3 호출 adapter, PostgreSQL pgvector staging/검색, 학년·분류 필터, BM25+RRF+어휘 재정렬, 인용 대조, 검색 평가 CLI를 구현. 원본/권리/분류/승인 미확보, 실제 PostgreSQL/Ollama 실행 및 검색 품질 미검증. 실제 공개 0 유지. 119개 MISSING 57, PARTIAL 58, IMPLEMENTED 4; 전체 NOT_TESTED 119. 기존 API/DB 설계 유지. [보고서](TASK10_REPORT.md), [가이드](rag/TASK10_RAG_GUIDE.md). 다음 TASK-11.

## TASK-11 갱신 (2026-12-13 KST)
Ollama Qwen2.5:7B API adapter, LangGraph 그래프, 12개 도구 dispatcher, 개발용 임시 작업 및 대화, 검수/해시 기반 일반화된 긴급 상태 머신 및 게스트 고정 fallback API를 추가했다. 9개 라우트 신규(전체 59), DB 85개와 head 유지. MISSING 39, PARTIAL 76, IMPLEMENTED 4; 전체 요구사항 검증 NOT_TESTED 119, 공개 0. 실제 로컬 테스트 106개 통과, LangGraph 설치 의존 테스트 1개 건너뜀, API 계약 정적 검사 18개 통과. 실제 DB/Redis/Celery/Ollama/LangGraph/전문가 검수 미검증, TASK-12 도구 제공기관 5개는 unavailable, 영구 대화/DB outbox/전역 부하 제한 후속 구현. [보고서](TASK11_REPORT.md), [가이드](agent/TASK11_AGENT_GUIDE.md). 다음 TASK-12.

## TASK-12 갱신 (2026-12-13 KST)
공식 문서 기반 외부 제공기관 adapter, 민방위 표준 CSV 수동 import, 검수 매핑, 거리·동의·캐시/쿼터·갱신·AI 연결·SMTP probe를 추가. 9개 REST API 신규(전체 68), 기존 85개 테이블 및 Alembic head 유지. MISSING 29, PARTIAL 86, IMPLEMENTED 4, 전체 NOT_TESTED 119, 공개 0. 전체 로컬 128개 통과/1개 skip, 정적 계약 18개 통과. 공식 API·RSS 실제 데이터 수신 0, 지역/측정소 매핑 0, 메일 0. 모든 외부 서비스 기본 비활성, 이용조건 검토 필요. [보고서](TASK12_REPORT.md), [가이드](integrations/TASK12_LIVE_GUIDE.md). 다음 TASK-13.

## TASK-13 갱신 (2026-12-13 KST)
게스트 기본 도움 요청 UI, 승인·출처·전문가 증빙·회수·만료 검증, 유한 프로토콜 분기, ECDSA P-256 서명 번들 및 Android Room/WorkManager 갱신 기반, 지역별 공공데이터 화면 연결. 새 REST 4개(전체 72/135), DB 85개/head 유지. 160개 Python 테스트 통과/1 skip, API 계약 18개, 순수 JVM 20개 검사 통과. 실제 Android Gradle/APK/실기기/DB·외부 API/전문가 승인 미검증. MISSING 26, PARTIAL 89, IMPLEMENTED 4, VERIFIED 0; 119개 전체 기능 NOT_TESTED, 실제 공개 0. [보고서](TASK13_REPORT.md), [가이드](emergency/TASK13_EMERGENCY_GUIDE.md). 다음 TASK-14.

## TASK-14 갱신 (2026-12-13 KST)
관리자 콘텐츠 6종 CRUD, 3자 검수·공개, 회수, source 증빙, 긴급 seal/별도 서명 작업, RAG 승인 및 활성화, 카드뉴스 추출형 초안 및 AI 퀴즈 초안/outbox를 개발 전용 구현. 126/135 REST 작업 등록, 87개 테이블 코드(0005). MISSING 21, PARTIAL 94, IMPLEMENTED 4, VERIFIED 0. 전체 pytest 170 pass/1 skip, 정적 계약 18 pass, 실제 기본 HTTP 8 pass, offline SQL 생성 성공. 실DB·외부서비스·원본/전문가·APK 미검증, 공개 콘텐츠 0. [상세 보고서](TASK14_REPORT.md). 다음 TASK-15.

## TASK-15 갱신 (2026-12-13)
Android Compose 화면 및 API 연결, 모바일 API 3개 추가(버전은 미승인 404). 129/135 등록; MISSING 16, PARTIAL 99, IMPLEMENTED 4, 전체 기능 NOT_TESTED 119. APK 빌드 실패(Gradle/SDK 부재), 승인 및 공개 콘텐츠 0. [보고서](TASK15_REPORT.md), [가이드](mobile/TASK15_ANDROID_GUIDE.md). 다음 TASK-16.

## TASK-16 갱신
Ubuntu 중앙 스테이징의 독립 Compose·host Nginx TLS·비공개 접근·역할별 DB 계정 및 권한·백업/복원·모니터링·CI 설정 추가. 모델 호출을 DB 트랜잭션 밖으로 분리하고 재검증 후 초안 저장, Redis 임시 상태 namespace 무효화 및 Outbox 재시도 연결. MISSING 10, PARTIAL 105, IMPLEMENTED 4, 전체 기능 NOT_TESTED 119, VERIFIED 0, 공개 0. 129/135 REST, 87 DB, 기존 12 도구 유지. 실제 Python 181 pass/1 skip, Nginx 로컬 TLS 12, GPG 합성 백업 3, 기존 JVM 47, API 계약 18 pass. 실제 중앙 서버·Docker·DB·모델·APK·공식 자료/전문가 승인 미검증. [보고서](TASK16_REPORT.md), [가이드](deployment/TASK16_DEPLOY_GUIDE.md). 다음 TASK-17.

## TASK-17 갱신
TASK-16 통합본 342개 파일 인벤토리 및 정적 검사, 119개 요구사항별 잔여 사유 점검. 등록 REST 135/135 (기존 계약 그대로); 비공개 합성 export/알림·서명된 Debug 전용 버전 검증, 0006 개인정보 보조 테이블, 암호화 Room 위치 checkpoint, 검역 RAG staging 연결, Outbox 만료 후 재시도 및 파일 방어 추가. MISSING 6, PARTIAL 109, IMPLEMENTED 4, 전체 검증 NOT_TESTED 119, 공개 0. 실제 PostgreSQL/Redis/AI/Android SDK/외부 API 및 전문가 검수 미확보. 상세 [보고서](TASK17_REPORT.md), [119행 점검표](integration/REQUIREMENT_AUDIT.csv), [실행 가이드](integration/TASK17_RUN_GUIDE.md). 다음 TASK-18.


## TASK-18 갱신
PARTIAL / NO_GO. 204 pytest pass/1 skip, 기본 135개 API gate, 12 실제 loopback TLS, 55 JVM, 120개 로컬 동시 요청, 18 계약 정적 검사. 5개 보안 코드 수정, 공개 권고 4건 및 후보 pin 3개 갱신(설치 실패). 119개 MISSING 4, PARTIAL 111, IMPLEMENTED 4, 전체 NOT_TESTED 119, VERIFIED 0, 공개 0. 공식 교육·긴급 전문가 평가 NOT_RUN, APK 없음. [보고서](TASK18_REPORT.md), [검사 가이드](testing/TASK18_TEST_GUIDE.md). 다음 TASK-19.

## TASK-19 — PARTIAL / NO_GO
실제 백엔드 215개 통과, 1개 skip; 기존 JVM 55개 및 로컬 TLS 12개 통과. 최신 비공개 APK 회수시 자동 과거 버전 제공 제한 및 서명 검사 후 최신 상태 재확인. 별도 읽기 전용 APK 검증 도구 추가. 전체 Android 빌드/서명/실기기/실 DB·AI·공식 자료·전문가·법적 승인 미확보. Release variant와 운영 공개 차단 유지. 119개 상태는 MISSING 4, PARTIAL 111, IMPLEMENTED 4, VERIFIED 0 유지. 증빙: docs/release/VALIDATION_TASK19.json, RELEASE_GATE_TASK19.md.

## TASK-20 — PARTIAL / NO_GO
합성 복구·인계·개인정보 삭제/보관·FCM 검증·임베드·외부 도보 링크·암호화 재전송·6종 관리자 구조화 폼·다중 문서 staging·비공개 APK 회수. MISSING 4/PARTIAL 111/IMPLEMENTED 4/VERIFIED 0, 공개 0. 신규 22 Python 검사 포함 237 pass, 1 skip; 신규 JVM 12, API 계약 18, 로컬 TLS 12. 실제 Android/PG/AI/전문가/법적 승인 없음. [보고서](TASK20_REPORT.md).

## TASK-21 — PARTIAL / NO_GO
실제 로컬 환경 재확인 및 공식 설치 시도 실패(Python3.12/DB/Docker/Gradle/SDK 미확보 및 DNS 실패). SQLite UUID affinity 시험 결함 수정, 최종 pytest 241 pass/1 skip, JVM 67, syntax 21 files, TLS 12, 기본 loopback 120 requests, API 계약 18 pass. 신규 PG probe/수동 CI와 Docker 도구 복사 보완(실DB·CI 미실행). MISSING 4/PARTIAL 111/IMPLEMENTED 4/VERIFIED 0, 공개 0, APK 0. [보고서](TASK21_REPORT.md), [실행 가이드](environment/TASK21_RUN_GUIDE.md). 다음 TASK-22.

## TASK-22 (PARTIAL / NO_GO)
43개 출처 조사 행, 35개 학년×대분류 게시 제목 확인, 18개 영상 후보(신규6), 실제 원본/재생/권리/전문가 승인 0. 신규 비공개 intake/staging 검증 경로 추가. 257 pytest pass/1 skip, API18/18. 119 요구사항 IMPLEMENTED4/PARTIAL111/MISSING4/VERIFIED0 유지. 상세 `TASK22_REPORT.md`, `content/task22/REMAINING_TASK22.md` 참조.

## TASK-23 — PARTIAL / NO_GO
관리자·RAG·긴급 지침 경로의 원본/권리 증빙 검사 및 비공개 예약 재색인 추가. 275 pytest pass/1 skip, JVM67, API18, 로컬 TLS12·HTTP120, GPG 합성 파일 검사3. 실DB·AI·SDK·공식 원본·권리·전문가 미확보. IMPLEMENTED4/PARTIAL111/MISSING4/VERIFIED0, 전체 완료 기준 NOT_TESTED119. [보고서](TASK23_REPORT.md), [가이드](integration/task23/TASK23_RUN_GUIDE.md). 다음 TASK-24.

## TASK-24 — PARTIAL / NO_GO
IMPLEMENTED4/PARTIAL111/MISSING4/VERIFIED0. 일반 교육/카드 조회 권리 재검증 보완. 283 pytest pass/1 skip, JVM67, 계약18/18, TLS12, 로컬 HTTP120, GPG 합성 파일 복원. 실DB·AI·SDK·실기기·실제 공식 자료 및 운영 승인 미확보. Release 및 공개 비활성. [최종 보고서](TASK24_REPORT.md).
