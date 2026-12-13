# TASK-06 DB/백엔드 실행 및 검증 가이드

개발 환경 전용. 기존 TASK-03 SQL을 직접 실행하지 말고 Alembic만 사용한다. 초기 migration은 PostgreSQL 16 + pgvector 개발 DB를 전제로 한다. 기존 TASK-05의 revision `0001_dev_vector`에서 `0002_business_schema`로 올라가며 신규 DB도 순차 적용된다. 수동 생성된 `skylibrary` 스키마와 병합하지 않는다. 파괴적 downgrade는 의도적으로 차단한다. 실제 DB 검증 후에만 운영 배포를 고려한다.

## Windows PowerShell (프로젝트 루트)

Docker Desktop 시작 후:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\start_dev.ps1
docker compose ps -a
docker compose logs migrate
docker compose exec -T api python -m alembic -c backend/alembic.ini current
docker compose exec -T api python -m scripts.verify_task06_db
```

마지막 명령은 **신규/비어 있는 개발 DB 전용**으로 사용자 및 공개 콘텐츠가 없는지 확인하고 테스트 fixture를 롤백한다. 기존 사용자 데이터가 있는 DB에서는 실행하지 않는다. 실제 API 주소는 `http://127.0.0.1:8000/api/v1/health` (API_PORT 변경 시 해당 포트)이다. Nginx는 이전 단계처럼 liveness만 외부에 제공한다. 내부 DB readiness 및 학년 조회는 아래와 같이 컨테이너 내부에서 확인한다.

```powershell
docker compose exec -T api python -c "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8000/api/v1/ready').read().decode())"
docker compose exec -T api python -c "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8000/api/v1/education/grades').read().decode())"
```

## Linux

```bash
bash scripts/start_dev.sh
docker compose ps -a
docker compose logs migrate
docker compose exec -T api python -m alembic -c backend/alembic.ini current
docker compose exec -T api python -m scripts.verify_task06_db
```

## 오프라인 개발 검사

개발 의존성 설치 후 프로젝트 루트에서:

```bash
python -m pytest backend/tests -q
python scripts/validate_api_contract.py
python -m alembic -c backend/alembic.ini heads
```

실제 DB URL이 없어도 오프라인 SQL 컴파일을 하려면 **실제 비밀값 대신** 예시 DSN을 사용한다. PowerShell: `$env:DATABASE_URL='postgresql+psycopg://offline:offline@localhost/offline'` 후 `python -m alembic -c backend/alembic.ini upgrade head --sql` (끝난 뒤 `Remove-Item Env:DATABASE_URL`). Linux: `DATABASE_URL='postgresql+psycopg://offline:offline@localhost/offline' python -m alembic -c backend/alembic.ini upgrade head --sql`. 이 명령은 DB에 접속하지 않는다. 실제 적용은 Docker의 migrate 서비스가 담당한다.

## 구조와 책임

- `backend/app/models/schema.py`: TASK-03 전체 79개 테이블의 명시적 Table + declarative class 매핑. 스키마 이름은 `skylibrary`. 관계는 FK로 표현하며 ORM navigation `relationship()`는 필요한 서비스에서 후속 추가한다.
- `backend/alembic/versions/0002_business_schema.py` 및 `sql/0002_business_schema.json`: 불변 revision과 동결 SQL 문장. 이전 migration은 유지하며 트랜잭션은 Alembic이 소유한다. public.alembic_version 사용. 실제 DB에 적용하기 전 별도 개발 DB에서 검증한다.
- 초기 seed: 역할 5개 및 학년군 5개만. 사용자·관리자·공식 분류·영상·RAG·응급 지침을 임의 생성하지 않는다.
- `core/db.py`: 연결 풀, UTC, 타임아웃, 요청 세션, 명시적 commit/rollback. 쓰기 서비스는 `with transaction() as session:`을 소유하며 repository는 임의 commit하지 않는다.
- `repositories/reference.py`, `services/reference.py`: 학년군의 실제 DB 조회 및 DTO 변환. 분류 조회 helper는 미공개이며 정확한 공식 분류 데이터는 TASK-09에서 확보한다.
- `repositories/owned.py`: 승인된 내부 principal의 사용자 ID로 객체 조회/잠금 범위를 한정한다. 보호 API 및 JWT 인증은 TASK-07까지 비활성이다. 테스트에서 쓰는 principal override는 실제 인증 기능이 아니다.
- `repositories/published.py`와 `repositories/vector.py`: 승인·공개 뷰 기반 읽기, index_id 제한 및 1024차원 cosine 거리. 검색 파이프라인·평가·승인 데이터는 TASK-09/10 이후.
- `models/vector.py`: 실제 실행은 pgvector 패키지를 사용한다. 패키지가 없는 정적 검사 환경에만 DDL 표현용 타입을 제공하며 벡터 값 bind/result 처리를 명시적으로 거부한다. 실제 PG 및 모델 연동과 다르다.
- `core/access.py`: 인증 기본 거부, 활성 사용자와 역할/MFA 검증 함수. DB 역할 분리/RLS는 아직 없고 실제 운영 서비스 계정 분리는 후속 작업이다.
- `main.py`/`api/router.py`: `/health`, 내부 `/ready`, 내부 `/education/grades`, 요청 ID, 공통 오류 형식. readiness는 DB 스키마 준비 여부이며 전체 서비스 준비나 전문가 검수 완료를 의미하지 않는다.

## 주의 및 후속 작업

실제 PostgreSQL 및 pgvector 적용, 드라이버 설치, 스키마 동등성 introspection, 제약조건 및 벡터 연동, DB 권한 분리, 불변 콘텐츠 검증·회수, 실제 사용자 객체 인가, 민감 데이터 정책, 실제 PostgreSQL 트랜잭션과 장애 복구는 추가 검증이 필요하다. Alembic autogenerate 초안을 그대로 실행하지 말고 view 및 SQL 표현식 인덱스의 차이도 수동 검토한다. Nginx 공개 경로는 변경하지 않았다. 일반 사용자 배포는 금지한다.
