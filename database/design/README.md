# TASK-03 PostgreSQL 상세 설계
기준: TASK-01/02 및 119개 요구사항. 신규 설계만 포함한다. 실제 서비스 스키마, Alembic migration 또는 ORM 구현 완료가 아니다.

| 파일 | 사용 목적 |
|---|---|
| schema_draft.sql | PostgreSQL 16 + pgvector 후보 DDL, 빈 검증용 DB 전용 |
| seed_reference_draft.sql | 5개 역할 및 5개 학습 학년 참조값만 초기화. 관리자/실사용자/교육 자료 없음 |
| TABLE_CATALOG.md | 영역별 테이블과 역할 |
| DATA_DICTIONARY.csv | 전체 컬럼, 자료형, 기본값, NULL, PK 및 inline FK |
| FOREIGN_KEYS.csv | 모든 FK 및 ON DELETE |
| CONSTRAINTS_INDEXES.csv | 컬럼·테이블 제약과 명시 인덱스 |
| schema_catalog.json | 기계 판독 설계 기준 |
| erd/all.svg, erd/*.svg | 전체 ERD와 영역별 상세 ERD, dot 원본 포함 |
| DESIGN_RULES.md | 무결성, 공개, 동시성, DB 접근 경계 |
| VECTOR_SEARCH.md | pgvector, 정확 검색, 선택 ANN, 인덱스 릴리스 |
| RETENTION_AND_DELETION.md | 보관·삭제·백업 정책 |
| REQUIREMENTS_TRACE_TASK03.csv | 119개 요구사항별 데이터 계약 연결 및 후속 작업 |
| VALIDATION_PLAN.md | 검증 상태와 실제 DB 검사 계획 |
| verification_draft.sql | 빈 테스트 DB에서 실행할 SQL 스모크 검증 초안 |

후속 TASK-06에서 `backend/alembic/`을 유일한 migration 경로로 사용. 이 DDL을 운영 DB에 직접 적용하지 말고 SQLAlchemy 모델 및 Alembic revision으로 이관하고 실제 PostgreSQL 및 vector 확장 환경에서 검증한다. TASK-04에서는 API 요청/응답과 권한 및 변경 트랜잭션을 본 설계 기준으로 구체화한다.
