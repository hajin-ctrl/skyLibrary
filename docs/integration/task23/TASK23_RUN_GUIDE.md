# TASK-23 실행 및 실제 통합 재현 가이드

개발용/비공개. 운영 공개, Release variant, 학생 실계정, 실제 FCM 발송 금지. TASK21_RUN_GUIDE 및 TASK19_INSTALL_OPERATIONS를 선행한다.

## 현재 검증 가능한 명령

프로젝트 루트, 전용 Python 3.12 및 의존성 설치 후:

```bash
python -m pip install -r backend/requirements-dev.txt
python -m pip check
python -m pytest -q backend/tests
python -m scripts.validate_api_contract
python -m scripts.task22_content validate
python -m scripts.task21_environment
python -m scripts.verify_task16_tls
python -m scripts.verify_task16_backup
python -m scripts.verify_task18_load
python -m scripts.verify_task13_jvm
python -m scripts.verify_task15_jvm
python -m scripts.verify_task17_jvm
python -m scripts.verify_task20_jvm
```

TLS/GPG 도구는 격리된 합성 시험용 키를 임시로 만들며 실제 계정/서명키가 아니다. 배포 키는 별도 관리. 위 검사 결과로 운영 승인하지 않는다. PostgreSQL 오프라인 SQL만 생성하려면 빈 접속정보의 방언 전용 `DATABASE_URL=postgresql+psycopg://`를 해당 명령에만 적용하고 `python -m alembic -c backend/alembic.ini upgrade head --sql` 실행. 접속하는 실제 PG 주소가 아니다.

## 실제 중앙 개발 서버

`docs/environment/TASK21_RUN_GUIDE.md`, `docs/deployment/TASK16_DEPLOY_GUIDE.md`, `docs/release/TASK19_INSTALL_OPERATIONS.md`의 독립 스테이징 절차 사용. 실제 서버/도메인/인증서/키를 준비하고 운영자가 검증한 비공개 IP만 허용한다. 실제 일회용 PG 환경에서 `infrastructure/staging/verify_db.sh`와 `python -m scripts.verify_task21_pg --disposable` 등 기존 검증 도구 사용(정확한 인자와 빈 DB 조건은 TASK21 가이드 및 --help 확인). 운영 DB에서 파괴 검사 금지. 실제 Redis/Celery/스케줄러/Ollama/LangGraph 및 DB 권한 검증 필요. Android는 JDK17/Gradle8.9/SDK35를 공식 설치하고 `gradle -p android --no-daemon assembleDebug lintDebug testDebugUnitTest` 수행. 실제 생성된 Debug APK만 사용; Release 계속 비활성. 비공개 GitHub Actions 수동 Workflow는 기존 TASK21 설정 유지, 이번 실행하지 않음.

## 권리 검사 변경 (기존 관리자·CLI 통합)

1. 실제 원본 및 별도의 실제 권리 증빙 파일을 비공개 `data/raw/` 아래에 둔다. 스테이징 서버에서는 `/app/data/raw`에 마운트된 실제 경로 기준. 파일 및 부모 심볼릭 링크/`..` 금지. 원본 64MiB, 증빙 4MiB 상한. 관리자 원본 업로드 자체 기존 20MB 상한.
2. `docs/admin/SOURCE_EVIDENCE_TEMPLATE.json`의 기존 출처 확인 항목과 신규 `scope_record`를 채운다. 원본과 증빙의 실제 SHA256, 공식 URL 및 DB source UUID, 편집자/검수자 UUID, UTC 날짜, 별도 파일 경로, 권리 범위 6개(`ALLOWED/DENIED/UNKNOWN`)가 필요하다. template은 전부 빈 값/UNKNOWN이며 허가가 아니다. `scope_record.evidence`는 기존 `permission_ref` 입력과 일치해야 한다. 검수자는 실제 활성 리뷰어 MFA 세션, 작성자(증빙 준비자)는 별도 활성 편집자 계정이어야 한다. DB expires_at은 권리 종료일의 UTC 00:00을 넘지 않고 기존 90일 한도 이내여야 한다.
3. `python -m scripts.task14_admin verify-source <source UUID> <실제 증빙 JSON>`을 격리된 개발 환경에서 사용한다. 별도 권리 범위 없이 기존 자유 텍스트만 넣으면 거부된다. 저장된 permission_ref는 task23-source-rights-v1 JSON으로 바뀌지만 DB 컬럼과 0006 마이그레이션은 그대로다. 기존 free-text verified 출처와 예전 인덱스는 새 승인/재색인/긴급·RAG 실제 사용 검사를 통과하지 못한다. 이전 DB를 임의 UPDATE로 우회하지 말고 비공개로 회수하고 실제 원본/증빙을 새 버전으로 재검수하는 이전 계획을 세운다(실DB 데이터 이전 자동화 미구현).
4. `docs/content/task22/PERMISSION_TEMPLATE_TASK22.json`의 실제 scope 및 별도 교육 전용 선언을 사용한다. TASK09 extract, TASK10 stage, TASK17 extraction-hash/stage, TASK22 stage-private가 공통 검증을 적용한다. TASK10/TASK22 카탈로그 source ID와 DB UUID는 다르므로 실제 매핑 확인이 필요하다. 관리자 ingest는 DB에 등록한 동일 권리 receipt 및 작성자 UUID, 동일 원본과 증빙 파일, 동일 범위를 요구한다. 해시 바인딩은 URL/원본·증빙 해시/검수자/준비자/기간/범위를 포함하고 로컬 파일 경로와 catalog/DB ID 표기 차이는 제외한다.
5. 권리별 gate: 일반 온라인 공개 `online_display`; 파생 퀴즈·시뮬레이션·카드 `adaptation`; 임베드 `video_embed`; RAG 추출 `private_extraction` 및 `rag_use`, 공개 시 `online_display`; 긴급 지침 `online_display`, `offline_distribution`, `adaptation`. 기존 독립 전문가·검수·공개 승인 절차는 모두 별도 적용. 해시와 서류 형식 검사가 서류 진위 또는 전문가 자격을 보증하지 않는다.
6. `prepare`와 `stage`는 원본/증빙 변경 및 만료를 거부한다. RAG manifest의 `rights_receipt_sha256`은 관리자 재색인/공개 및 실제 citation에서 재검증한다. 실제 임베딩 및 PG 저장은 이번 미실행. 파일 I/O 부하와 권한 변경을 실제 DB에서 검증한다. 긴급 상세 지침 및 번들 재구성에서도 동일 원본/권리 검사를 적용하며 실패 시 기존 기본 도움만 제공한다.

## 자동 재색인 (신규, 기본 비활성)

`ENABLE_RAG_REINDEX_SCHEDULE_TEST=false`, `RAG_REINDEX_MODEL_ID=` 기본값. 기존 `ENABLE_ADMIN_TEST`, `ENABLE_AUTH_TEST`, `ADMIN_SCHEDULE_ACTOR_ID` (실제 허용목록에 있는 합성 @example.invalid 편집자), `RAG_EMBEDDING_DIGEST` (실제 확인된 digest)와 정확히 대응하는 기존 DB model UUID가 필요한 비공개 테스트 기능. APScheduler 05:30 KST, 날짜+모델 일회성 Outbox, 4시간 deadline, worker에서 계정/역할/auth_version/설정/model digest 재검사. 관리자 MFA 세션을 위조하지 않는 예약 서비스 작업이며 승인/활성화 권한 없음. 입력 자료 부족 시 CONTENT_SHORTAGE. 실제 신규 문서 자동 ingest나 승인 기능이 아니다. 기존 `MAX_RELEASES=200` 제한 및 릴리스 보존 정책에 유의. 실제 PG ACL·동시성·스케줄러 미실행.

## 출처 확보 및 전문가 평가

`docs/content/task22/`의 원본 43개 출처 기록, 영상 18개 후보, 35개 영역 게시 목록 및 권리 표는 변경하지 않았다. 신규 `SOURCE_RECHECK_TASK23.csv`와 `logs/network_probes.json` 참고. 공식 페이지 메타데이터만 다시 확인했으며 실제 원본/영상/권리/전문가 승인 0건. 평가 목표 Hit@5≥90%, 위험 행동/필수 신고 누락 0은 실제 평가셋 확보 후 측정. 현재 null/미측정.
