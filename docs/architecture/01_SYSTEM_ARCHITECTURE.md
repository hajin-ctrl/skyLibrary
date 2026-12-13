# TASK-02 — 시스템 아키텍처
기준일: 2026-12-12 KST | 상태: 설계 기준선(실행 코드 아님)

## 1. 범위 및 결정
TASK-01의 ORIGINAL_SPEC, REQUIREMENTS, SAFETY_POLICY 및 119개 요구사항을 유지한다. 기존 버전 코드·APK·전처리 데이터를 재사용하지 않는다. 초기 단일 Ubuntu GPU 호스트의 Docker Compose 구조를 채택하되 논리적 경계를 분리한다. 여러 서버로 확대할 수 있으나 초기 HA는 제공하지 않는다. 지도/메일/호스팅 공급자, 법적 처리조건, 모델 및 라이브러리 정확한 버전은 미확정이다. 본 설계는 API/DB 상세 계약을 위한 기준이며 TASK-03/04에서 스키마 확정, TASK-05에서 호환성 확인 후 버전 고정한다.

## 2. 구성 및 신뢰 경계
```mermaid
flowchart TD
    U[Android 앱] -->|HTTPS 443| N[Nginx]
    U --> L[Room: 검수된 오프라인 번들 및 로컬 기록]
    U --> DIAL[Android ACTION_DIAL: 사용자 직접 확인]
    U -->|공개 제한 SDK 키| MAP[지도 SDK / 공식 플레이어]
    N --> F[FastAPI: 인증 및 서비스 API]
    F --> P[(PostgreSQL + pgvector)]
    F --> R[(Redis: 제한 / 캐시 / 큐)]
    R --> A[AI Worker: LangGraph / RAG / 검증]
    R --> B[Content / Integration Worker]
    S[단일 Scheduler] --> R
    A --> P
    A --> O[Ollama: Qwen2.5:7B + BGE-M3]
    A -->|권한 검사된 내부 도구| I[공통 서비스 어댑터]
    F --> I
    B --> I
    B --> P
    I --> E[공공데이터 / 메일 / 공식자료]
    B --> V[(원본 및 가공 파일 저장소)]
```
위 도식의 I는 별도 공개 서비스가 아니라 backend의 공유 모듈이며 Worker에서도 동일한 인가·캐시 정책을 적용한다. 사용자 앱에서 DB, Redis, Ollama에 직접 접근 금지. 지도 SDK와 공식 영상 플레이어는 공급자 허용 정책을 따른다. 지도 호출이 위치를 외부에 전송하는지 명시하고 개인정보 검토 후 활성화한다. AI Worker와 콘텐츠 Worker는 별도 큐/프로세스이며 LLM 작업이 일반 API를 점유하지 않도록 한다.

## 3. 컴포넌트 책임과 기술 연결
| 컴포넌트 | 기술/책임 | 입력 → 출력 | 실패 시 |
|---|---|---|---|
| Android | Compose/MVVM/StateFlow, Retrofit/OkHttp, Room, WorkManager, Media3 | 사용자 입력 → API 요청, 검증된 UI 모델 | 오프라인 진입, 재시도/최신성 표시 |
| Nginx | TLS 종료, 본문 크기/시간 제한, 라우팅 | HTTPS → 내부 FastAPI | 503 및 앱 로컬 긴급 경로 |
| Backend | FastAPI/Pydantic, SQLAlchemy, psycopg, Alembic | 요청+인증 → DTO/오류 | 표준 오류, 트랜잭션 롤백 |
| DB | PostgreSQL, pgvector | 관계형 데이터/벡터 → 트랜잭션 결과 | 쓰기 중단, 복구 절차 |
| Redis | 캐시, rate limit, Celery broker | TTL 데이터 및 작업 메시지 | 비필수 캐시 우회, 보호된 작업은 실패 처리 |
| AI Worker | LangGraph, Ollama client, BGE-M3/Qwen, 제한 도구 | job_id, 인증된 범위 → 검증된 결과 | 제한 시간 후 근거 없음/안전 경로 |
| 콘텐츠 Worker | 수집/전처리/인덱스/카드뉴스 | 승인된 작업 → 버전 및 검수 대기 레코드 | 이전 승인 버전 유지 |
| Scheduler | 단일 APScheduler 프로세스 | 시간/작업 키 → 중복 방지 enqueue | 작업 이력 기반 재시도 |
| 파일 저장 | 초기에는 전용 비공개 볼륨, 해시 기반 ID | 공식 원본/파생물 → 내부 참조 | 누락 시 공개 금지 |
| 외부 연동 | HTTPX, 공급자별 어댑터 | 제한 입력 → 정규화 DTO | 타임아웃/캐시/unknown 상태 |

초기 작업 큐는 Celery+Redis 제안 채택(상호 호환 확인은 TASK-05). Scheduler가 enqueue만 하고 실행은 Worker에서 담당. 영구 작업 상태/결과의 기준은 PostgreSQL, Redis는 유실 가능한 중간 계층이다. 관리자 웹은 신규 범위에 포함하지 않는다. Android의 관리자 화면과 관리자 API를 사용한다.

## 4. 모듈 경계 및 소유권
| 경로 | 소유 데이터/역할 | 의존 방향 |
|---|---|---|
| android/ | 화면, 클라이언트 모델, 승인된 로컬 번들, 기록 동기화 | REST 계약만 |
| backend/app/api/ | 라우팅, 의존성 주입, 사용자 인가 | services, schemas |
| backend/app/core/ | 설정, 인증 정책, 에러, DB 세션, 공통 로그 | 외부에 비밀 미노출 |
| backend/app/services/ | 인증/교육/퀴즈/훈련/검수/긴급/카드뉴스 도메인 | repositories, integrations |
| backend/app/repositories/ | SQLAlchemy 접근, 트랜잭션 | models |
| backend/app/integrations/ | 외부 서비스 adapter, normalized DTO | HTTPX, cache |
| ai/ | graphs, retrievers, embeddings, tools, guardrails, evaluation | backend 공유 DTO/인가된 서비스 인터페이스; API route 직접 import 금지 |
| database/ | ERD, seeds 문서, 복구 절차 | 실제 스키마 변경은 backend/alembic 단일 관리 |
| data/ | 공식 원본/전처리/검수 자료 | 원본 해시, 버전, 출처; 공개 승인 별도 |
| infrastructure/ | compose, Nginx, 배포, 관측성 | 환경별 설정 |

Android는 DB 모델을 직접 공유하지 않고 OpenAPI 기반 DTO 사용. API 요청에서는 서비스 단위 트랜잭션을 사용하며 외부 I/O/LLM 작업 동안 DB 트랜잭션을 열어두지 않는다. 작업 생성과 큐 발행의 불일치는 transactional outbox 또는 동등한 재전송 설계로 처리한다.

## 5. 대표 데이터 흐름
- 교육: 앱 학년/분류 선택 → FastAPI 공개 버전 필터 → DB 목록 → 공식 플레이어 재생 → 기록 저장(로그인 또는 기기 로컬). 외부 앱 이동만으로 완료 처리 금지.
- 퀴즈: 승인된 문항 조회(정답 제외) → 제출 → 서버 채점/해설/기록을 한 트랜잭션에 저장. 시도 ID와 멱등 키 사용. 비회원은 승인된 공개 퀴즈의 로컬 기록만 선택 가능.
- 모의훈련: 승인 시나리오 버전 고정 → session → 선택지/응답 검증 → 분기/채점 → 재개/완료. 실제 긴급 화면과 시각·상태 분리, 진짜 위험 입력은 훈련 중단 후 긴급 모드 제안.
- 대기질: 위치 동의 또는 수동 지역 선택 → 어댑터 → 측정소/농도와 공식 경보 분리 → 출처·관측/수집시각·상태 포함. 팝업은 닫기 가능, 긴급 접근 차단 금지.
- AED/대피: 위치는 요청 중에만 처리(기본 저장 안 함), 공식 좌표/유형/운영시간/확인 불가를 구분, 직선거리 표기, 길찾기는 외부 SDK로 사용자 실행. 재난 적합성 우선. 지도 탐색이 신고를 지연하지 않게 한다.
- 카드뉴스: KST 일자별 스케줄 → 공식 자료 수집/중복 제거 → 후보 생성 → 검수 → 승인된 3개 목표로 게시. 부족하면 실제 개수 표시(조작/미검수 자동 게시 금지).
- 관리자: 권한 확인 → 초안 등록 → 독립 검수 → 공개/회수 → 검색 인덱스 및 캐시 갱신, 감사 기록.

## 6. 환경 경계
개발/스테이징/운영의 DB, Redis, 원본 저장소, 키, 앱 base URL, 관리자 계정을 분리한다. 운영은 HTTPS만 허용; debug의 로컬 HTTP 예외는 운영 빌드에 포함하지 않는다. APK에는 운영 base URL과 제한된 SDK 키만 포함하며 DB/JWT/SMTP/공공 API 비밀 키는 서버 비밀 저장으로 주입. 공인 도메인, GPU, 모델 digest, 이메일/지도 업체는 확보 후 확정.
