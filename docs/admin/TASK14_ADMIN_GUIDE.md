# TASK-14 관리자 개발 전용 실행 가이드

운영 서비스나 실제 미성년자 계정은 활성화하지 않는다. `APP_ENV=development`, `ENABLE_ACCOUNT_REGISTRATION=false`, `ENABLE_AI_CHAT=false`, `ENABLE_PUBLIC_CONTENT=false`, `ENABLE_CONTENT_SCHEDULE=false` 유지. 테스트 데이터 및 독립된 허용 이메일 계정만 사용한다. 기존 TASK-07의 인증 및 MFA 설정, 역할 할당 CLI를 먼저 수행한다. 편집자, 검수자, 공개 관리자는 서로 다른 계정이어야 한다. 별도 서명 운영자는 최고 관리자이며 요청자와 달라야 한다. 관리자 경로는 공용 Nginx allowlist에 추가하지 않는다.

## 개발 설치와 마이그레이션

프로젝트 루트에서 Docker와 기존 `.env` 준비 절차를 따른다. 신규 0005는 PostgreSQL 환경에 적용 전에 백업 및 복구 시험이 필요하다. 실제 DB 마이그레이션은 이번 작업에서 미검증.

```powershell
py -3.12 scripts/init_env.py
docker compose -f docker-compose.yml -f docker-compose.admin.yml --profile workers up -d --build
docker compose -f docker-compose.yml -f docker-compose.admin.yml exec -T api python -m alembic -c backend/alembic.ini current
```

기존 migration 서비스와 실행 순서를 확인하고 필요한 경우 신규 개발 DB에서 `python -m alembic -c backend/alembic.ini upgrade head`. 내부 접근만 허용된 개발 환경에서 `ENABLE_AUTH_TEST=true`, `ENABLE_ADMIN_TEST=true` 및 기존 테스트 이메일/키를 설정한다. 전체 운영 플래그는 변경하지 않는다. 로컬 카드 목록 테스트는 `ENABLE_LEARNING_TEST=true` 조건도 필요하다. 기존 설정 절차와 API 계약의 DTO, `Idempotency-Key`를 사용한다. 공개 Nginx를 통한 관리자 API 노출을 금지한다.

## 검수 흐름

1. 편집자: `/api/v1/admin/{videos,quizzes,simulations,rag/documents,card-news,emergency/protocols}`에 초안을 작성. 수정은 새로운 버전. DELETE는 archive 및 회수이며 물리 파기가 아니다. 출처는 공식 허용 목록 확인. 첨부 원본을 `data/raw` 내부 비공개 경로에 저장, SHA-256과 실제 수집 일시 기록.
2. 별도 검수자가 출처 원본, 최신성, 이용허가, 실재 기관을 직접 조사한 뒤 `SOURCE_EVIDENCE_TEMPLATE.json`을 작성한다. 빈 항목이나 PENDING을 임의로 PASS로 바꾸지 않는다. 다음 CLI는 MFA 완료 access token을 마스킹 입력으로 요청한다. 파일은 실행 환경의 비공개 raw 볼륨에서도 접근 가능해야 한다.

```powershell
python -m scripts.task14_admin verify-source <source_uuid> <evidence.json>
```

3. 편집자가 `/admin/content/versions/{id}/seal`, 검수자가 `/admin/content/review`, 제3의 관리자가 `/admin/content/publish` 호출. `review_note`는 JSON 문자열이며 일반 콘텐츠는 CONTENT_REVIEW_TEMPLATE, 긴급은 TASK13의 REVIEW_ATTESTATION_TEMPLATE 사용. `reviewed_hash`는 실제 seal 반환값. 영상은 별도의 `/admin/videos/validate` 필수. 승인 유효기간은 출처의 만료 및 최대 90일 이내. 출처 증빙 검수일/수집일 구분. 전문가 증빙 형식 검사는 실제 자격 및 권한 확인을 대체하지 않는다.
4. 긴급 별칭은 봉인 전에 해당 작성자만 `python -m scripts.task14_admin aliases <version_uuid> <aliases.json>` (JSON 문자열 배열). `required_facts` 목록은 DB facts와 scenario_aliases 객체로 저장. 별칭은 canonical seal에 포함.
5. 공개 회수: `/admin/content/revoke`; 출처 회수는 `python -m scripts.task14_admin revoke-source <source_uuid>`; 관련 번들 및 인덱스 자동 회수/retire, outbox 기록. 이미 오프라인 기기에 있는 서명본은 연결 또는 만료 전까지 즉시 회수 불가. 외부 캐시 push 삭제는 미구현.

## RAG / 카드 / 퀴즈

`/admin/rag/uploads`는 JSON base64 원본을 검역 저장하며, 업로드 grant는 작성자/파일 해시/만료에 결합된다. 해당 업로드 초안에서 자동 청킹·임베딩으로 이어지는 파이프라인은 아직 미완료. 기존 TASK10 operator stage 절차로 생성한 미승인 문서와 staging 인덱스를 사용한다. `adopt-staged <version_uuid>`로 작성자와 정확한 locator 연결, `extraction-pass <version_uuid> <evidence.json>`는 독립 검수자만 가능(증빙 키 version_id, file_sha256, prepared_sha256, extraction=PASS, evidence_ref). 단일 문서 locator 100개 제한. 실제 원본과 해시 및 source 권리 일치가 필수. `public_rag=true` 별도 허가 증빙 및 독립 콘텐츠 검수/공개 후 인덱스 승인. 50건 이상 reviewed_candidate 평가셋과 Hit@5 >= 0.9의 실제 평가 기록이 필요. 승인과 활성화는 다른 관리자. reindex는 기존 유효 임베딩 재구성만 수행, 신규 임베딩 생성 및 회수 문서 자동 제외 재구축은 미완료.

`/admin/card-news/generate`와 `/admin/quizzes/generate`는 검수 전 초안 작업만 생성한다. `card_reuse`, `quiz_derivation` 명시 허가가 있는 승인된 RAG 원문과 실제 locator 필요. 카드는 추출형, 하루 최대 3개(KST), 부족 시 CONTENT_SHORTAGE. 자동 스케줄은 기본 비활성; `ENABLE_ADMIN_SCHEDULE_TEST` 및 전용 편집자 `ADMIN_SCHEDULE_ACTOR_ID` 설정시 KST 06:00 실행. 스케줄은 검수/공개하지 않는다. 실패 시 운영자 점검 및 수동 생성. 퀴즈 LLM 호출을 잠금 트랜잭션 안에서 수행하므로 실제 운영에서 회수 지연을 일으킬 수 있다. 실서비스 전 I/O 분리, 재검증 및 부하 시험 필수.

## 긴급 오프라인 서명

관리자가 `/admin/emergency/bundles`로 발급 작업을 큐에 등록한다. TASK13에서 생성한 암호화 개인키는 프로젝트 외부의 신뢰된 환경에 저장한다. 요청자와 다른 MFA 최고 관리자가 그 환경에서만 다음 CLI를 실행한다. 키 암호는 마스킹 입력. 요청자 세션이 유효해야 한다. 일반 작업 worker는 개인키를 받지 않는다.

```powershell
python -m scripts.task14_admin sign-bundle-job <job_uuid> --key <external_encrypted_private_key.pem>
```

`DELETE /admin/emergency/bundles/{id}`로 회수. 기존 TASK13 CLI의 직접 발급/회수 우회 경로는 차단. 발급 대기 작업의 만료 정리 자동화는 미완료. 실제 승인 원본/서명키/번들 없음.

## 검사

```powershell
python -m pytest -q backend/tests
python -m scripts.validate_api_contract
```

로컬 검증 170 pass / 1 skip; SQLite 합성 데이터와 모의 인증 의존성을 사용. 실제 PostgreSQL 0005, Redis/Celery, SMTP, LLM, 전문가 평가, APK 미검증. 서버 상태 API는 의도적으로 보수적 degraded/unavailable을 반환하며 실시간 종합 헬스 집계는 미완료. 감사로그는 성공 작업/조회 기록 중심, 변경 전후와 실패 감사 및 내보내기는 미완료. 실제 서비스 공개 금지.
