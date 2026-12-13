# 하늘빛 도서관 (SkyLibrary)

## 1. 프로젝트 개요

하늘빛 도서관(SkyLibrary)은 초등학생부터 고등학생까지의 안전교육과 실제 응급·재난 상황 대응을 지원하기 위한 AI 기반 모바일 안전교육 플랫폼이다.

학교 안전교육 7대 표준안을 기반으로 학년별 안전교육, 영상 학습, 퀴즈, 카드뉴스, AI 질의응답, 상황별 모의훈련 및 공공데이터 기반 안전정보 제공 기능을 구성하였다.

RAG, LangGraph, Function Calling 기술을 활용하여 상황에 적합한 안전정보와 근거 자료를 제공할 수 있도록 설계하였으며, Android 모바일 애플리케이션과 중앙 서버를 연동하는 통합 서비스 구조를 구축하였다.

## 2. 프로젝트 개발 현황

- TASK-01 ~ TASK-24 단계별 개발 작업 수행
- 전체 시스템 아키텍처 및 데이터베이스 설계
- 백엔드 REST API 구현
- 사용자 인증 및 권한 관리 시스템 구축
- Android 모바일 애플리케이션 개발
- RAG 기반 AI 검색 시스템 구축
- LangGraph 기반 AI 에이전트 구현
- 공공데이터 API 연동 모듈 개발
- 긴급 대응 및 오프라인 지원 시스템 구축
- 관리자 및 콘텐츠 관리 시스템 구현
- 중앙 서버 배포 환경 구성
- 통합 테스트 및 보안 점검 수행
- 최종 개발 인계 및 배포 관리 문서 작성

### 최종 개발 성과

| 구분 | 개발 및 검증 결과 |
|---|---:|
| 개발 작업 | TASK-01 ~ TASK-24 |
| REST API | 135개 |
| 관리 요구사항 | 119개 |
| AI 에이전트 도구 | 12개 |
| 데이터베이스 테이블 | 88개 |
| Python 테스트 성공 | 283개 |
| Python 테스트 건너뜀 | 1개 |
| Kotlin/JVM 검증 | 67개 |
| 로컬 TLS 검증 | 12개 |
| HTTP 검증 | 120개 |

## 3. 주요 기능

### 3.1 안전교육 서비스

- 학교 안전교육 7대 표준안 기반 콘텐츠 분류
- 초등학교 1~2학년, 3~4학년, 5~6학년, 중학생, 고등학생별 학습 구조
- 안전교육 영상 제공 및 학습 진도 관리
- 학습 내용 기반 퀴즈 및 결과 관리
- 안전교육 카드뉴스 제공
- 사용자별 학습 이력 관리

### 3.2 AI 안전교육 에이전트

- RAG 기반 안전 관련 지식 검색
- 공식 안전교육 자료 기반 답변 생성 구조
- LangGraph 기반 상황 판단 및 대화 흐름 관리
- Function Calling 기반 외부 서비스 호출
- 사용자 상황에 따른 단계별 추가 질문
- 답변 근거 및 출처 제공
- 검수되지 않은 정보에 대한 출력 제한
- 다중 RAG 인덱스 및 재색인 관리

### 3.3 응급·재난 대응

- 상황별 긴급 대응 안내 시스템
- 화재 및 응급 상황별 대응 시나리오
- 심정지 및 기도폐쇄 등 응급상황 대응 구조
- 신고 및 주변 도움 요청 지원
- 상황별 모의훈련
- AED 위치정보 제공 모듈
- 대피시설 위치정보 제공 모듈
- 실시간 재난정보 연동 모듈
- 오프라인 긴급 대응 콘텐츠 지원

### 3.4 공공데이터 기반 안전정보

- AED 위치정보 API
- 대피시설 정보 API
- 실시간 재난정보 API
- 미세먼지 및 초미세먼지 정보 API
- 감염병 관련 정보 수집
- 공식 기관 콘텐츠 및 외부 데이터 관리
- 외부 지도 및 길찾기 연동 구조

### 3.5 회원 및 관리자 시스템

- 회원가입 및 로그인
- 이메일 인증
- 사용자 인증 및 권한 관리
- 관리자 계정 관리
- 사용자 학습 기록 관리
- 모의훈련 결과 관리
- 개인정보 관리 및 삭제
- 콘텐츠 등록·수정·검수·승인 관리
- 콘텐츠 권리 증빙 관리
- 관리자 복구 및 서비스 인계 관리

## 4. 기술 스택

| 개발 분야 | 적용 기술 |
|---|---|
| 모바일 애플리케이션 | Android, Kotlin |
| 백엔드 | Python, FastAPI |
| 데이터베이스 | PostgreSQL |
| ORM | SQLAlchemy |
| DB 마이그레이션 | Alembic |
| AI 에이전트 | LangGraph, Function Calling |
| 지식 검색 | RAG |
| 생성형 AI 모델 구성 | Qwen2.5:7B |
| 임베딩 모델 구성 | BGE-M3 |
| 서버 환경 | Ubuntu, Docker Compose |
| 웹 서버 및 프록시 | Nginx |
| 통신 보안 | HTTPS, TLS |
| 알림 연동 | FCM |
| 백엔드 테스트 | Pytest |
| 모바일 테스트 | Kotlin/JVM |
| API 명세 | OpenAPI, REST API |

## 5. 프로젝트 디렉터리

- `android/`: Android 모바일 애플리케이션
- `backend/`: 백엔드 서버 및 REST API
- `ai/`: RAG 및 AI 에이전트
- `database/`: 데이터베이스 설계 및 마이그레이션
- `database/design/`: 상세 데이터베이스 설계
- `data/`: 교육 콘텐츠 및 데이터 관리
- `infrastructure/`: 서버 및 배포 환경 구성
- `scripts/`: 개발·검증·데이터 관리 스크립트
- `docs/`: 프로젝트 설계 및 개발 문서

## 6. 프로젝트 주요 문서

- [원본 프로젝트 명세서](docs/ORIGINAL_SPEC.md)
- [최종 요구사항 명세서](docs/REQUIREMENTS.md)
- [119개 요구사항 관리표](docs/REQUIREMENTS_MATRIX.csv)
- [구현 상태 보고서](docs/IMPLEMENTATION_STATUS.md)
- [전체 개발 계획](docs/DEVELOPMENT_PLAN.md)
- [외부 서비스 및 연동 요구사항](docs/EXTERNAL_REQUIREMENTS.md)
- [안전 및 개인정보 보호 정책](docs/SAFETY_POLICY.md)

## 7. 단계별 개발 성과

### TASK-01 — 프로젝트 기획 및 요구사항 정의

프로젝트의 개발 목적, 주요 기능, 서비스 대상, 기술 스택 및 단계별 개발 계획을 수립하였다. 총 119개의 요구사항을 기준으로 기능 구현 및 검증 관리 체계를 구성하였다.

### TASK-02 — 시스템 아키텍처 설계

Android 애플리케이션, 백엔드, 데이터베이스, AI 에이전트 및 외부 공공데이터 서비스의 통합 아키텍처를 설계하였다.

- [상세 아키텍처 문서](docs/architecture/README.md)
- [개발 보고서](docs/TASK02_REPORT.md)

### TASK-03 — 데이터베이스 설계

사용자 계정, 학습 기록, 교육 콘텐츠, 퀴즈, 모의훈련, 관리자 및 AI 관련 데이터의 관리 구조를 설계하였다.

- [DB 설계 문서](database/design/README.md)
- [개발 보고서](docs/TASK03_REPORT.md)

### TASK-04 — REST API 설계

모바일 애플리케이션, 백엔드, 데이터베이스 및 AI 서비스 간 통신을 위한 REST API와 OpenAPI 명세를 작성하였다.

- [REST API 상세 설계](docs/api/README.md)
- [OpenAPI 명세](docs/api/openapi.yaml)
- [개발 보고서](docs/TASK04_REPORT.md)

### TASK-05 — 개발 환경 구축

프로젝트의 개발 환경, 의존성 관리, 서버 실행 및 검증 절차를 구성하였다.

- [개발 환경 및 실행 가이드](docs/development/SETUP.md)
- [개발 보고서](docs/TASK05_REPORT.md)
- [검증 결과](docs/development/VALIDATION_TASK05.json)

### TASK-06 — 백엔드 및 데이터베이스 구현

FastAPI 기반 백엔드와 SQLAlchemy ORM, PostgreSQL 데이터베이스 및 Alembic 마이그레이션 구조를 구축하였다.

- [백엔드 및 DB 구현 가이드](docs/development/TASK06_DB.md)
- [개발 보고서](docs/TASK06_REPORT.md)
- [검증 결과](docs/development/VALIDATION_TASK06.json)

### TASK-07 — 사용자 인증 시스템 구현

회원가입, 로그인, 이메일 인증, 사용자 권한 및 관리자 인증을 위한 시스템을 구현하였다. 인증 기능과 개인정보 보호를 위한 관리 구조를 구성하였다.

- [개발 보고서](docs/TASK07_REPORT.md)
- [인증 시스템 가이드](docs/development/TASK07_AUTH.md)
- [인증 DB 설계](docs/development/AUTH_SCHEMA_TASK07.md)

### TASK-08 — 학습 서비스 구현

학년별 안전교육 콘텐츠, 영상 학습, 진도 관리, 퀴즈 및 학습 결과 관리 기능을 구현하였다.

- [개발 보고서](docs/TASK08_REPORT.md)
- [학습 서비스 실행 가이드](docs/development/TASK08_LEARNING.md)
- [검증 결과](docs/development/VALIDATION_TASK08.json)
- [API 목록](docs/development/TASK08_RUNTIME_ROUTES.csv)

### TASK-09 — 공식 안전교육 콘텐츠 관리 체계 구축

공식 기관의 안전교육 자료를 조사하고, 학년별·주제별 콘텐츠 분류 및 검수 관리 체계를 구성하였다.

- [개발 보고서](docs/TASK09_REPORT.md)
- [콘텐츠 관리 가이드](docs/content/TASK09_CONTENT_GUIDE.md)
- [공식 출처 확인표](docs/content/SOURCE_AUDIT.csv)
- [학년별 콘텐츠 범위](data/candidates/coverage.csv)
- [검증 결과](docs/content/VALIDATION_TASK09.json)

### TASK-10 — RAG 시스템 구축

안전교육 자료의 검색, 문서 분할, 임베딩, 인덱스 관리 및 검색 성능 평가를 위한 RAG 처리 구조를 구현하였다.

- [개발 보고서](docs/TASK10_REPORT.md)
- [RAG 실행 및 평가 가이드](docs/rag/TASK10_RAG_GUIDE.md)
- [검증 결과](docs/rag/VALIDATION_TASK10.json)

### TASK-11 — AI 에이전트 구현

LangGraph와 Function Calling을 활용한 AI 에이전트를 구현하였다. 상황 판단, 추가 질문, 외부 도구 호출, 근거 기반 답변 및 안전한 응답 제한 구조를 구성하였다.

- [개발 보고서](docs/TASK11_REPORT.md)
- [AI 에이전트 실행 가이드](docs/agent/TASK11_AGENT_GUIDE.md)
- [검증 결과](docs/agent/VALIDATION_TASK11.json)

### TASK-12 — 공공데이터 연동 모듈 구현

AED, 대피시설, 재난정보, 대기환경 및 외부 공식 데이터 제공 서비스와 연결할 수 있는 API 연동 모듈을 구축하였다.

- [개발 보고서](docs/TASK12_REPORT.md)
- [외부 서비스 연결 가이드](docs/integrations/TASK12_LIVE_GUIDE.md)
- [공식 출처 및 이용조건](docs/integrations/PROVIDER_CATALOG.csv)
- [검증 결과](docs/integrations/VALIDATION_TASK12.json)

### TASK-13 — 긴급 대응 및 오프라인 시스템 구현

긴급 대응 화면과 단계별 안내 구조를 구현하였다. 디지털 서명 기반 콘텐츠 검증, 오프라인 데이터 관리 및 안전한 콘텐츠 갱신 체계를 구성하였다.

- [개발 보고서](docs/TASK13_REPORT.md)
- [긴급 대응 시스템 가이드](docs/emergency/TASK13_EMERGENCY_GUIDE.md)
- [검증 결과](docs/emergency/VALIDATION_TASK13.json)

### TASK-14 — 관리자 및 카드뉴스 시스템 구현

관리자 콘텐츠 등록, 수정, 검수, 승인, 카드뉴스 관리 및 운영 기능을 구현하였다.

- [개발 보고서](docs/TASK14_REPORT.md)
- [관리자 시스템 가이드](docs/admin/TASK14_ADMIN_GUIDE.md)
- [검증 결과](docs/admin/VALIDATION_TASK14.json)

### TASK-15 — Android 애플리케이션 개발

Android 모바일 애플리케이션의 주요 화면과 사용자 인터페이스를 구성하고, 백엔드 API와 연동할 수 있는 모바일 서비스 구조를 구현하였다.

- [개발 보고서](docs/TASK15_REPORT.md)
- [Android 개발 가이드](docs/mobile/TASK15_ANDROID_GUIDE.md)
- [검증 결과](docs/mobile/VALIDATION_TASK15.json)

### TASK-16 — 중앙 서버 배포 환경 구축

Ubuntu, Docker Compose 및 Nginx를 기반으로 중앙 서버 배포 환경을 구성하였다. TLS 통신, 데이터베이스 접근 권한, 암호화 백업, 복구 및 모니터링 구조를 구축하였다.

- [개발 보고서](docs/TASK16_REPORT.md)
- [서버 배포 가이드](docs/deployment/TASK16_DEPLOY_GUIDE.md)

### TASK-17 — 전체 시스템 통합

Android, 백엔드, 데이터베이스, AI 에이전트 및 외부 연동 모듈의 통합 구조를 정리하고, 전체 119개 요구사항을 대상으로 구현 상태 및 검증 항목을 관리하였다.

- [통합 개발 보고서](docs/TASK17_REPORT.md)
- [통합 실행 가이드](docs/integration/TASK17_RUN_GUIDE.md)
- [요구사항 전수 점검표](docs/integration/REQUIREMENT_AUDIT.csv)
- [검증 결과](docs/integration/VALIDATION_TASK17.json)

### TASK-18 — 통합 테스트 및 보안 평가

기능별 테스트, 통합 테스트, 보안 점검 및 전문가 평가를 위한 검증 체계를 구성하였다. 테스트 결과와 보안 개선사항을 문서화하였다.

- [검증 보고서](docs/TASK18_REPORT.md)
- [테스트 재현 가이드](docs/testing/TASK18_TEST_GUIDE.md)
- [보안 점검 결과](docs/testing/SECURITY_FINDINGS.md)
- [전문가 평가 관리](docs/testing/EXPERT_EVALUATION_STATUS.json)

### TASK-19 — 최종 개발 인계

프로젝트의 설치, 실행, 운영, 유지보수 및 릴리스 관리에 필요한 개발 인계 문서를 작성하였다.

- [최종 릴리스 관리 문서](docs/release/RELEASE_GATE_TASK19.md)
- [설치 및 운영 가이드](docs/release/TASK19_INSTALL_OPERATIONS.md)
- [최종 개발 보고서](docs/TASK19_REPORT.md)
- [119개 요구사항 관리표](docs/REQUIREMENTS_MATRIX.csv)

### TASK-20 — 서비스 기능 고도화

관리자 복구, 개인정보 관리, FCM 검증 모듈, 영상 임베드, 외부 길찾기, 선택형 데이터 재전송, 관리자 입력 화면, 다중 RAG 및 비공개 APK 회수 구조를 보완하였다.

- [개발 보고서](docs/TASK20_REPORT.md)
- [실행 가이드](docs/completion/TASK20_RUN_GUIDE.md)

### TASK-21 — 실행 환경 및 배포 체계 정비

Python, Docker, PostgreSQL 및 Android SDK 기반의 실행 환경 재현 절차와 최종 배포 준비사항을 정리하였다.

- [실행 환경 가이드](docs/environment/TASK21_RUN_GUIDE.md)
- [검증 결과](docs/environment/VALIDATION_TASK21.json)
- [환경 관리 문서](docs/environment/REMAINING_TASK21.md)

### TASK-22 — 공식 콘텐츠 검수 체계 구축

공식 안전교육 자료의 출처, 원본, 이용권한, 전문가 승인 및 공개 인덱스 등록에 필요한 콘텐츠 검수 체계를 구성하였다.

- [개발 보고서](docs/TASK22_REPORT.md)
- [공식 출처 조사표](docs/content/task22/SOURCE_AUDIT_TASK22.csv)
- [콘텐츠 등록 가이드](docs/content/task22/TASK22_CONTENT_GUIDE.md)
- [검증 결과](docs/content/task22/VALIDATION_TASK22.json)

### TASK-23 — 콘텐츠 검증 및 RAG 고도화

공식 자료의 원본 및 권리 증빙 검증을 관리자 승인, RAG 처리, 긴급 상세정보 조회 기능에 통합하였다. 콘텐츠 변경에 대응하기 위한 예약 재색인 구조를 구현하였다.

- [개발 보고서](docs/TASK23_REPORT.md)
- [통합 실행 가이드](docs/integration/task23/TASK23_RUN_GUIDE.md)
- [관리 문서](docs/integration/task23/REMAINING_TASK23.md)

### TASK-24 — 최종 통합 및 품질 검증

교육 콘텐츠와 카드뉴스의 권리 증빙 재검증, 부적합 콘텐츠 차단, 서비스 안전성 강화 및 최종 통합 검증을 수행하였다.

최종 검증에서는 Python 테스트 283개, Kotlin/JVM 검증 67개, 로컬 TLS 검증 12개, HTTP 검증 120개의 성공 결과를 확보하였다.

전체 135개 REST API, 119개 요구사항, 12개 AI 에이전트 도구 및 88개 데이터베이스 테이블을 기반으로 통합 개발 결과를 정리하였다.

- [최종 개발 보고서](docs/TASK24_REPORT.md)
- [최종 릴리스 관리 문서](docs/release/task24/RELEASE_GATE_TASK24.md)
- [설치 및 운영 가이드](docs/release/task24/TASK24_INSTALL_OPERATIONS.md)

## 8. 안전성 및 개인정보 보호

하늘빛 도서관은 학생을 대상으로 하는 안전교육 서비스의 특성을 고려하여 다음과 같은 안전 관리 체계를 적용하였다.

- 공식 기관 자료 중심의 안전정보 관리
- AI 답변의 근거 및 출처 관리
- 미검수 콘텐츠 출력 제한
- 긴급 대응 정보의 승인 및 무결성 검증
- 사용자 개인정보 최소 수집
- 사용자 인증 및 접근 권한 관리
- HTTPS 기반 통신 보안 구조
- 콘텐츠 이용권한 및 증빙 관리
- 관리자 감사 및 변경 이력 관리
- 오프라인 콘텐츠 무결성 검증
- 부적합 콘텐츠에 대한 자동 차단

## 9. 최종 개발 결과

하늘빛 도서관은 안전교육, AI 질의응답, 상황별 모의훈련, 응급·재난 대응, 공공데이터 연동, 사용자 관리 및 관리자 시스템을 하나의 모바일 서비스로 통합하기 위한 프로젝트이다.

TASK-01부터 TASK-24까지 단계별 개발을 통해 모바일 애플리케이션, 백엔드, 데이터베이스, AI 에이전트 및 서버 인프라의 통합 개발 기반을 구축하였으며, 기능 검증과 유지보수에 필요한 문서화 작업을 수행하였다.

향후 공식 콘텐츠 승인, 외부 서비스 운영 연동, 실제 APK 빌드 및 실기기 검증, 전문가 검수와 운영 환경 검증을 거쳐 최종 공개 배포를 진행할 수 있도록 구성하였다.

**현재 상태: 통합 개발 결과 정리 및 최종 배포 준비 단계**

## 10. 프로젝트 기대 효과

하늘빛 도서관은 학생들이 평상시 안전교육을 학습하고, 실제 응급·재난 상황에서는 필요한 정보를 신속하게 확인할 수 있도록 지원하는 것을 목표로 한다.

기존의 일방향적인 안전교육 방식에서 벗어나 AI 기반 질의응답, 상황별 추가 질문, 모의훈련 및 공공데이터를 활용함으로써 학생들의 안전 대응 능력 향상과 실생활 중심의 안전교육 활성화에 기여하고자 한다.

**SkyLibrary — 배움에서 실천으로, 안전한 일상을 위한 AI 안전교육 플랫폼**
