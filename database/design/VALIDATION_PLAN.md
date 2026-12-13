# 검증 보고 및 후속 DB 테스트
## 이번 단계
- 스키마 카탈로그 기반 DDL, 컬럼 사전, 제약/인덱스 목록, FK 목록 및 ERD 생성. 생성 중 모든 FK 대상/컬럼 존재, 참조 대상 PK/UNIQUE, 생성 순서 검사를 수행.
- PostgreSQL 서버/psql 및 pgvector 실행 환경이 현재 컨테이너에 없어 실제 SQL 실행, ORM/Alembic migration, 쿼리 성능 및 데이터 무결성 런타임 검증은 NOT_TESTED. 정적 검사는 DB parser/실행 검증을 대체하지 않는다.
- 원래 119개 기능 상태는 그대로 MISSING/NOT_TESTED/비공개. TASK-03 설계 산출물은 완료로 분리한다. DB-04는 ERD 설계는 작성했으나 ORM 모델 구현 미완료이므로 코드 상태를 올리지 않는다.

## TASK-05/06 검증 절차
1. 빈 임시 PostgreSQL + pgvector 환경 시작, 버전 확인. psql -X -v ON_ERROR_STOP=1 -d <disposable_db> -f database/design/schema_draft.sql 실행(운영 금지). reference seed 및 verification_draft.sql 실행. 이후 Alembic으로 동일 스키마를 새 DB에서 재현하고 실제 catalog 비교. CREATE EXTENSION 권한 확인.
2. 모든 FK/unique/check 정상·실패 fixture 검사: 다른 버전 퀴즈 선택지/훈련 선택지/프로토콜 분기, 중복 username/email, 토큰 parent/family 불일치, 동일 active index, 미승인 publication, 좌표 범위, 만료, 카드 slot. 동시 경쟁 및 transaction rollback 검증.
3. 공개 view 테스트: 승인 전/봉인 전/해시 불일치/출처 미검수/회수/만료 데이터 제외, 활성 release 전환, 삭제 후 캐시 무효화. 추가 서비스 검사: 불변 봉인, 승인 권한/작성자 분리, graph 검증, 최신 검수, 공개 롤백.
4. 사용자별 소유권/role 및 DB grant, 삭제 cascade/SET NULL, 로그·큐 비밀 금지, 백업 복원 후 삭제 재적용. 위치 및 실제 미성년자 데이터 없이 합성 fixture만 사용.
5. 실제 BGE-M3 1024 응답 확인 및 cosine 쿼리, 한국어 검색 평가, EXPLAIN, 정확 검색 대비 ANN 평가. 성능 목표는 TASK-02 유지.
6. API·DB migration downgrade/upgrade 및 백업 복구 실측. 검증 보고서에 환경/버전/명령/실제 결과/실패 및 수정 기록. 공개 조건은 법률/전문가 검수까지 필요.
