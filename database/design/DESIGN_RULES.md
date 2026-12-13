# 데이터베이스 설계 규칙 및 결정

## 공통 규약
- PostgreSQL 16을 초기 후보로 선정(실제 지원 버전과 배포 이미지 digest는 TASK-05 확인). `skylibrary` 스키마, UUID v4(gen_random_uuid), UTC timestamptz, 일일 카드 날짜는 KST. 정수 revision은 낙관적 동시성용. 모든 DB 연결은 search_path를 고정하고 매개변수 바인딩. `updated_at`은 쓰기 서비스/ORM에서 갱신(DDL에 자동 트리거 없음). 참조 ID 외부 전달은 UUID 또는 고정 코드.
- 논리 콘텐츠 ID는 contents.id, 구체 버전은 content_versions.id; video/quiz/rag/emergency/simulation/card_news 세부 테이블의 id는 version ID. 이전 문서의 emergency_scenarios는 contents(kind=emergency)로 표현하며 별도 중복 테이블을 만들지 않는다. 영상/문서의 학년·분류 다대다 매핑은 공통 테이블 사용. `education_categories`는 학년별 계층; 공식 자료 확보 후 정확한 7대 대/중/소 분류 입력. 분류 depth와 부모 depth 차이/순환/대분류 7개 및 매핑 커버리지는 서비스 검증.
- 정답, 위험 행동 절차, 검수 초안, 인증 비밀, 관리자 로그는 공개 API DTO에 포함하지 않는다. source URL은 수집 시스템에서 허용한 공식 출처인지 검수. `source_status=verified`가 실제 검수되었음을 임의로 설정하지 않는다. 공개 조회는 published_content/public_rag_candidates/public_emergency_protocols를 기반으로 하며 API가 객체 권한과 모드·버전·회수 상태 재검사. 데이터베이스 뷰만으로 모든 인가를 보장하지 않음.
- 원문 파일 및 번들은 비공개 객체 저장 경로(서버 파일 볼륨으로 초기 운영 가능), 해시 SHA-256. 별도 영속 볼륨과 백업. object_uri는 내부 참조이고 비밀 URL 금지. 공공 데이터에는 시설 좌표만 저장하고 사용자 좌표 저장 금지.

## 승인 및 버전 트랜잭션 (TASK-06 이후 구현 필수)
1. 논리 ID 및 새 버전을 만든 후 세부 데이터/출처/학년·분류를 입력. 작성자가 완료하면 canonical serialization(정렬된 단계/문항/청크/출처 포함)에 대해 SHA-256을 계산하고 sealed_at 기록. 봉인 후 본문 및 하위 테이블 수정/삭제 금지(서비스 + DB trigger 또는 제한 role 설계 후 구현); 변경은 새 버전. FK는 버전 및 타입 일치를 강제하지만 해시 재계산과 봉인 불변성은 DDL 초안만으로 보장하지 않는다.
2. 검수자는 등록자와 분리. 긴급 프로토콜은 전문가 승인 근거 및 검수 권한 확인, 검수 note에는 개인 민감정보 금지. 승인/반려 이벤트는 append-only; reviewed_hash 일치 및 가장 최근 유효 검수 확인. 출처 상태, 유형별 상세 데이터 존재, 영상 검사, 문제별 정답 1개 및 점수, 문서 추출 결과, 긴급 그래프 검사 통과 전 공개 금지.
3. 관리자 공개 트랜잭션은 contents 행 SELECT FOR UPDATE → 현재 승인·해시·출처·세부 검증 → 이전 공개 행 revoke → 새 publication INSERT → 캐시 무효화 outbox. partial unique index로 콘텐츠당 미회수 행 1개. 만료 행도 먼저 회수한 뒤 교체한다. 승인 철회/최신 반려/출처 오류는 즉시 회수 및 캐시 무효화; 공개 view는 회수/만료/출처 비검수/해시 불일치를 제외. 재승인 필요 시 새 검수 및 publication. 과거 세션/결과는 버전 고정, 회수본은 상세 콘텐츠 재노출 금지(점수 등 안전한 기록만).
4. 긴급/훈련 그래프 검증: entry 정확히 1, 모든 참조 같은 버전, 모든 질문에 unknown 선택지 및 안전한 종료 분기, 허용 UI action 목록, 접근 불가능/무한 루프/미정의 전이 검사. 긴급 질문/행동은 승인 텍스트만. 질문 없이 단계 전이가 필요한 경우 서버가 승인된 프로토콜에 정의된 NEXT 선택지를 통해 진행하도록 질문/분기 모델을 사용(문구·전이 전문가 검수). 안전 기본 UI는 DB와 독립. 서버 긴급 세션은 영구 테이블 없음, 필요한 경우 Redis TTL 15분(미확정 법적 정책), 위치/원문/의료 상세 저장 금지.
5. 오프라인 번들 발급 시 모든 멤버의 현재 승인·만료를 확인하고 manifest 해시/서명 및 최소 앱 버전 검증. 번들 만료는 멤버 지침 만료보다 늦을 수 없다. 회수 시 번들 폐기/갱신, 오프라인 즉시 회수 불가능 한계 유지. 서명 개인키는 DB에 저장하지 않음.

## 사용자 기록·작업 동시성
- 계정 생성 username/email lower unique, 정규화(Unicode/이메일 정책) 서비스에서 고정. 인증 챌린지는 행 잠금 및 만료/시도 검사, HMAC 해시 비교. 이메일 변경/가입은 verified challenge 1회 사용과 계정 변경을 동일 트랜잭션으로. Refresh rotation은 family 단위 직렬화 및 재사용 탐지 시 family 폐기. parent FK가 같은 사용자·family만 허용. 역할 변경 및 비활성화 시 auth_version 갱신 및 세션 회수.
- 진도 upsert는 (user_id, video_version_id)와 revision 조건으로; 위치/검증 시청 시간 구분, 영상 길이 초과/비정상 재생 제한은 서비스 검증. 외부 플레이어 tracking 불가능 시 완료 처리 금지. 퀴즈는 question/choice/attempt 버전 복합 FK, 서버가 채점하고 제출 행 잠금. 문항별 1정답은 unique partial index(최대 1), 공개 검사에서 최소 1. 모의훈련은 세션 revision 및 current_step 검사, answer/결과를 한 트랜잭션으로. 다른 사람의 ID 요청은 객체 인가로 차단.
- jobs/outbox_events: 실제 jobs 생성과 outbox 삽입을 한 트랜잭션, dispatcher가 SKIP LOCKED 또는 lease로 회수, 큐 전달 at-least-once 및 worker idempotency. payload 대신 ID, 만료·취소·권한 재확인. 큐에서 민감 데이터 금지. 멱등 키 hash+request hash, 동일 키/다른 본문 충돌. 공개 guest 긴급 읽기는 서버 개인 멱등 기록 불필요; 게스트 임시 처리는 rate limit 및 TTL만. scheduled_jobs의 (job_name,scheduled_for) unique로 중복 방지. 카드 일자·slot (1~3) 예약; publish_date/slot/contents.kind 일치 및 해당 일자의 승인 공개 3개는 서비스 트랜잭션·검증(미검수 자료를 채우지 않음).

## DB 역할 및 인덱스
- migration owner(DDL), app runtime(필요 DML), content/editor/reviewer용 API scope, background worker, backup/restore, 읽기 전용 운영 역할 분리. DB 접속 계정 비밀번호/secret은 환경 변수 또는 secret store. 실제 GRANT/RLS 정책은 TASK-06/07, 본 DDL은 역할 설정을 만들지 않음. public schema CREATE 권한 및 search_path 하이재킹 방지, 내부 네트워크만 노출. PostgreSQL RLS는 사용자별 트랜잭션 컨텍스트/풀 reset이 검증될 때 방어층으로 추가; 기본 필수는 서비스 객체 인가 및 테스트.
- PK/UNIQUE 자동 btree + FK 선두 인덱스(중복 최소화), 목록 user_id+시간/region+시간, expiry 정리 인덱스, GIN 검색어. 시설 좌표 btree로 bounding box 후보 및 실제 거리 계산; 대규모 지리 조회는 PostGIS 선택 검토. 운영 데이터 규모 EXPLAIN ANALYZE 후 중복/불필요 인덱스 조정.
- 공식/공개 상태, 승인/버전 불변성, 정책 처리, 로그 마스킹, 백업 암호화는 DB 스키마 외 계층에서 검증해야 한다. 본 단계는 실행/서비스 구현 완료가 아니다.
