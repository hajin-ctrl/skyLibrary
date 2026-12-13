# TASK-08 교육·퀴즈·모의훈련 백엔드 구현 보고서

## 범위
TASK-07 신규 프로젝트를 직접 기반으로 작업. 기존 119개 요구사항, 135개 REST 계약, 12개 AI 도구 계약, TASK-03의 79개 업무 테이블과 TASK-07 인증 보조 테이블 4개 보존. 과거 앱이나 RAG 코드/가공자료 재사용 없음. 신규 19개 REST 작업(학년 참조 포함 이 영역 20개, 전체 런타임 50/135개), 승인 기반 Repository/Service, 학습 데이터 보조 테이블 2개(총 85개), Alembic 0004_learning_runtime, CI 검증 명령, 테스트 및 가이드 추가.

## 구현 근거
| 기능 | 파일 | 결과 |
|---|---|---|
| 학년·분류·카탈로그·영상 상세 | backend/app/repositories/learning.py; backend/app/services/learning.py | 현재 공개 버전과 출처 검증, 영상 최신 pass 필터, 학년 및 하위 분류 필터, 서명 커서 |
| 진도·학습 이력 | backend/app/services/learning.py; backend/app/models/learning_runtime.py | 구간 합집합, 서버 상한, seek 제외, 외부 영상 untrackable, 소유자별 기록 |
| 퀴즈 | backend/app/services/learning.py | 문제 전용 공개 projection, 버전/선택지 검증, 서버 채점, 제출 후 해설, 오답 기록, 회수 시 숨김 |
| 모의훈련 | backend/app/services/learning.py | 검수된 그래프, 현재 단계 검증, 분기 및 재개, 종료 경로 점수, 대화 입력 정확 일치만 허용 |
| API | backend/app/api/learning_router.py; backend/app/main.py | TASK-04 19개 경로 등록, 개발 gate, Pydantic, 오류 처리, JWT 주체 의존성 |
| DB·멱등 처리 | backend/alembic/versions/0004_learning_runtime.py; backend/app/core/db.py | 2개 보조 테이블, 암호화 receipt, revision 및 owner 검사, 단일 transaction |
| 검증 | backend/tests/test_task08_learning.py; scripts/verify_task08_db.py | 합성 SQLite/HTTP 검증, 실행 환경 필요 PostgreSQL probe |

## 실제 검증 결과
- 기존 24개 + 신규 8개 백엔드 테스트 = 32개 PASS (실제 pytest 실행). 신규 학습 테스트는 SQLite 일부 DB 타입/부분 인덱스 변환 및 인증 세션 대역을 사용했다. 기존 인증 단위 테스트 별도 통과. 운영 PG 동시성 증거가 아니다.
- 실제 FastAPI/Uvicorn 로컬 HTTP: health 200, ready 503, videos/quizzes/simulations 403 (기본 공개 차단 확인; DB 준비 완료가 아님).
- 기존 계약 검사 18/18 PASS (135개 설계, 12개 도구, 정적 검사). 기존 스키마/DTO/계약 변경 없음. 런타임 등록된 50개 작업의 method/path/operation_id/status 일치 테스트 통과. 전체 OpenAPI 규격 검증 아님. 기존 jsonschema.RefResolver deprecation warning 유지.
- Alembic head 확인, 오프라인 upgrade SQL 생성 성공, 신규 테이블 PostgreSQL 방언 DDL 컴파일 성공. Python AST 및 Compose/CI YAML 파싱 통과. 실제 PostgreSQL DDL 실행 아님.

## 미검증/제한 사항
1. PostgreSQL, pgvector/psycopg, Docker, Windows 실행 환경 없음. 실제 마이그레이션, 실제 FK/복합 제약, 행 잠금과 동시 제출·회수 경쟁, SMTP 실연동, 실제 CI 실행 미검증. PostgreSQL probe 및 CI 추가; 실행 성공으로 표시하지 않음.
2. 5학년군 참조 유지. 7대 안전교육 공식 세부 분류/영상/퀴즈/훈련 자료 새 수집 및 적합성/출처/재생/권리 검수 미실행(TASK-09). 테스트 합성 자료는 test-only이며 기본 DB seed/공개 데이터 없음. 실제 공개 콘텐츠 0.
3. 미성년자 개인정보 처리 운영 정책 및 법적 검토 미완료. ENABLE_LEARNING_TEST=false/ENABLE_AUTH_TEST=false 기본, 운영 플래그 false, Nginx health 외 차단. 가입/기록의 운영 공개 금지 유지.
4. 영상 재생 이벤트의 실제 기기 수집과 플레이어 구현, 완전한 실제 시청 증명, 임베드 추적은 후속. 진도는 서버가 제한한 클라이언트 보고값이지 사용자 실제 시청의 증거가 아님.
5. 모의훈련은 교육용 고정 검수 그래프; 대화형은 표시 선택지와 정확 일치만 처리한다. LLM 기반 문맥 이해/동적 질문, 실제 긴급 대응, 공식 안전 검수 미구현. 복습 화면 및 실제 Android 구현 후속.
6. 콘텐츠 수정 불변성, 승인/회수 writer와 lock 일치, 동시 회수에 대한 응답 경계, receipt 만료 배치 삭제·계정 전체 파기, 테스트 API 요청 제한 및 전체 운영 보안은 후속. 기본 공개 차단 유지.

## 요구사항 상태
119개: MISSING 70, PARTIAL 45, IMPLEMENTED 4. 전체 수용 기준 VERIFIED 0(119개 NOT_TESTED 유지). TASK-07 대비 MISSING -16 / PARTIAL +16. EDU-02~11, SIM-01~06 신규 부분 구현. EDU-01 기존 부분 구현 유지, EDU-12 AI 퀴즈 생성 미구현 유지. Android 및 콘텐츠 검수까지 완료하지 않았으므로 전체 기능 구현 완료로 승격하지 않았다.

## 설계 결정 및 다음 단계
구간 중복 차단, 멱등 응답 암호화 및 revision, 커서 TTL 15분, 90%+end 완료 기준, 최대 120초 credit, 대화형 정확 일치, 초기 단계 점수 계산 기준을 채택. 공식 자료 및 실제 라이선스, 사용자 피드백으로 조정 가능. 기존 TASK-04 계약 보존. TASK-09는 신규 공식 분류/자료/영상/문항/시나리오 수집·가공·검수 파이프라인. 안전 전문가 승인 및 정책 충족 전 공개 금지.

참고: docs/development/TASK08_LEARNING.md, VALIDATION_TASK08.json, TASK08_RUNTIME_ROUTES.csv, TASK08_OFFLINE_MIGRATION.sql, docs/REQUIREMENTS_MATRIX.csv.
