# TASK-08 개발 전용 학습·퀴즈·모의훈련 백엔드

## 실행 범위와 안전 제한
기존 신규 프로젝트 TASK-07 기반. 운영 기능 플래그는 모두 false 유지. `ENABLE_LEARNING_TEST=false`가 기본이고, 학년 참조 API 외 이번 학습 API 19개는 직접 접근해도 403으로 차단된다. Nginx 개발 설정은 health 이외 차단. 개발 전용 테스트에서도 실제 미성년자 정보, 실제 응급 상황 또는 실제 개인정보를 수집하지 않는다. 공식 자료·영상·문항·훈련 콘텐츠 수집/검수는 TASK-09/14 이후이며 이 패키지의 실제 공개 콘텐츠는 0건이다. 자동 생성이나 검수되지 않은 자료를 운영용으로 공개하지 않는다.

## Windows / Docker 개발 DB 준비
1. ZIP을 풀고 `SkyLibrary` 폴더에서 Docker Desktop을 실행한다.
2. `py -3.12 scripts/init_env.py` (기존 .env 보존).
3. `docker compose up -d --build`.
4. `docker compose ps -a` 및 `docker compose logs migrate`로 마이그레이션 확인.
5. `docker compose exec -T api python -m alembic -c backend/alembic.ini current`: 예상 head `0004_learning_runtime`.
6. **비어 있는 일회용 개발 DB에서만** `docker compose exec -T api python -m scripts.verify_task08_db` 실행. 합성 자료만 트랜잭션 내부에 넣고 최종 rollback한다. 실제 PostgreSQL에서 순차 흐름을 검증하기 위한 스크립트이며 작성 환경에서는 실행되지 않았다. 예상 PASS는 실제 결과가 아니다. 기존 실제 자료/계정이 있는 DB에 사용하지 않는다. 실패하면 해당 테스트 DB를 보존하여 원인 분석하고 운영 DB에 적용하지 않는다.
7. 이전 DB 검사도 필요한 경우 `scripts.verify_task06_db`, `scripts.verify_task07_db`를 각각 신규 일회용 개발 DB에서 실행한다. TASK-07 테스트는 메일 대역을 사용하고 실행 후 정리하는 방식이다. 기존 테스트 데이터가 남아 있으면 TASK-08 스크립트는 실패하도록 되어 있다.

## 격리된 로컬 HTTP 확인
기본 Nginx 경로는 health 전용이다. 실제 테스트를 위한 추가 노출은 운영 배포가 아니다. `.env`의 `ENABLE_LEARNING_TEST=true`를 **합성 테스트용 개발 DB**에서만 설정하고 `docker compose -f docker-compose.yml -f docker-compose.auth-test.yml up -d --build`를 실행한다. 이 overlay는 127.0.0.1:8001에만 API 직접 연결을 허용한다. 기존 TASK-07 가이드대로 `ENABLE_AUTH_TEST=true`, 개발 테스트 이메일 allowlist, 테스트 정책 UUID, 비밀키를 구성한 경우에만 개인 기록 API를 테스트한다. 실제 학생 계정을 쓰지 않는다. 테스트 종료 후 `ENABLE_LEARNING_TEST=false`와 `ENABLE_AUTH_TEST=false`로 복원하고 overlay 컨테이너를 종료한다. 기본 .env 설정의 변경 없는 운영 공개는 불가능하다.

- `GET http://127.0.0.1:8001/api/v1/education/grades` : 초기 5개 학년군 조회(정상 DB일 때).
- `GET http://127.0.0.1:8001/api/v1/education/categories?grade_code=H` : DB에 아직 공식 분류 데이터가 없으면 빈 목록.
- `GET http://127.0.0.1:8001/api/v1/education/videos?grade_code=H&limit=20` : 승인 영상 없으면 빈 목록. 테스트용 스크립트는 승인 데이터를 DB에 남기지 않는다.
- `GET /api/v1/quizzes`, `GET /api/v1/simulations` : 승인 자료만, 빈 DB이면 빈 목록.
- 저장형 API: Authorization Bearer JWT 필요. 멱등 키는 `Idempotency-Key` 헤더의 16~128 ASCII 영숫자 및 `_.~-`; 서로 다른 쓰기에는 다른 키를 사용한다. 동일 payload/동일 키는 24시간 이내 재생 응답, 다른 payload/동일 키는 409. 콘텐츠 회수 후 기존 응답 재생 차단. Revision 불일치 409. 요청별 DB transaction, owner 범위 조회, 기존 로그인 세션 재확인.
- 목록 `limit` 1~100, `cursor`는 서명된 불투명 커서(15분). 조회 조건·사용자·limit이 동일해야 한다. 제목 검색은 q, 학년과 상위 분류의 하위 분류까지 필터링.

## 업무 처리 규칙
- 카탈로그: 기존 published_content 뷰에 현재 승인/반려, 공개/만료/회수, 버전 봉인·해시, 검증 출처와 HTTPS, 영상의 최신 검증 pass 조건을 추가 확인한다. URL/기관 표기의 실제 진위, 영상 재생/라이선스·학년 적합성은 콘텐츠 검수 담당자가 별도로 확인해야 한다. 공개 이전 데이터 변경 불변성, 승인/회수 writer와 동일한 잠금 규약은 TASK-14에 구현 및 통합 검증한다. 조회 시점의 승인 상태를 검사하지만 동시 회수와 응답 전달 경계의 보장은 미검증이다.
- 영상: 마지막 위치와 시청 구간의 합집합을 저장하여 반복 재생의 중복 누적을 제한한다. client delta와 경과 시간 중 작은 값, 요청당 최대 120초 및 연속 이동만 인정한다. seek·최초 요청은 시청 인정하지 않는다. 마지막 위치가 종료 지점 2초 이내이며 인정 구간 90% 이상 + end 이벤트일 때 완료. 외부 연결이나 추적 불가 영상은 untrackable, percent=null. 서버가 보는 재생 이벤트는 클라이언트가 제공한 값이므로 실제 시청 증명/부정 방지 보장은 아니다. 임베드 추적 및 MP4/HLS 실제 기기 재생은 TASK-15.
- 퀴즈: 승인 버전 고정, 답안 조회 전 정답/해설 제거, 모든 문항과 버전의 선택지 검증. 정답별 배점 서버 합산, 결과/답안/멱등 응답 동일 transaction. 제출 후 정답·해설, 오답 목록. 회수된 자료의 기존 점수/식별자는 남기되 설명·정답 키는 제거. 실제 문항 정확성/공식 근거 검수는 후속 단계.
- 모의훈련: 실제 긴급 대응이 아닌 교육용 시나리오. 그래프의 단일 entry, 모든 단계 도달 가능, 순환 금지, 종료 단계의 출구 금지, 각 전이 동일 버전 검증. 현재 단계의 선택지에 따라서만 전이. 대화형은 검수된 선택지 문구와 정규화 후 정확히 일치할 경우만 전이, 불명확하면 선택 요청, 원문 저장 금지. LLM 자유 문장 이해/동적 질문은 TASK-11 이후. 최대 점수는 유효 경로에서 얻을 수 있는 최대 배점. 종료 단계에 도달한 뒤 서버가 기록된 경로를 재계산하고 한 번만 완료. 실제 위험 상황 안내 기능과 별개이다.

## DB 변경 및 개인정보
기존 79개 업무 모델 및 4개 인증 보조 테이블 유지. 새 학습 보조 테이블 2개(총 85개):
- `learning_write_receipts`: 기존 idempotency_keys.id PK/FK (CASCADE), content_versions.id FK, AES-GCM 암호화 응답. 암호화 키는 auth key에서 별도 목적 키 파생, AAD는 키 ID/콘텐츠 버전. 재생 전 해당 버전 재승인 확인. 24시간 이후 재생 금지. 동일 키 재요청 시 만료 레코드 삭제; 전체 만료 레코드 정기 삭제 및 백업 파기는 후속 운영 작업.
- `learning_watch_segments`: user_id + video_version_id + start_second PK. learning_progress 복합 FK (CASCADE), 구간 범위 CHECK. 구간 합집합은 서비스 계층에서 정규화. PostgreSQL의 동시 쓰기 및 DB 레벨 구간 무중복 강제는 후속 검증/보완 대상.

개인 기록은 사용자별 소유 조건 및 활성 인증/개발 정책 확인. 계정 삭제 요청 이후 접근 차단은 TASK-07 기반으로 유지. 실제 파기·보관 기간의 법적 확정은 후속 작업. 실서비스 공개 플래그는 여전히 차단.

## 테스트
`python -m pytest -q backend/tests` : 기존 테스트 및 TASK-08 신규 테스트. SQLite에서 PostgreSQL 스키마 일부(시간/JSON/부분 인덱스)를 시험용으로 변환. 실제 SQLAlchemy Repository/Service 실행, 합성 콘텐츠만 사용. 신규 학습 테스트의 인증 주체/세션 확인은 테스트 대역으로 분리했고 TASK-07 테스트에서 인증 코드를 별도 확인했다. `python scripts/validate_api_contract.py`는 정적 설계 계약 검사. 실제 PostgreSQL·동시 요청·실제 SMTP·Android·공식 콘텐츠 검수와 운영 보안 검증을 대체하지 않는다.
