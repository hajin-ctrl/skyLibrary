# TASK-10 RAG 구현 및 개발 검증 안내 (비공개)

이 단계는 신규 프로젝트의 TASK-09만 연장한다. 이전 프로젝트 자료/임베딩을 재사용하지 않는다. TASK-09의 실제 공식 원본 0, 승인 0 상태를 변경하지 않는다. 본 ZIP에는 실제 원문·청크·벡터·공개 인덱스·평가셋이 없으며, 아래 명령을 실행하지 않은 한 DB에 어떠한 release도 생성되지 않는다. 공개 회원가입, 일반 AI, 콘텐츠 공개, 스케줄러 플래그는 모두 false 유지. 학생의 개인정보를 입력하지 않는다.

## 구현 모듈과 설계 결정

| 파일 | 역할 |
|---|---|
| `backend/app/rag/chunking.py` | 페이지/절 경계를 지키는 UTF-8 byte-budget 청킹, 원문 추출 텍스트의 문자 범위·SHA-256·중첩 |
| `backend/app/rag/embedding.py` | 로컬 Ollama `/api/tags` 및 `/api/embed`, 실제 모델 digest 비교, `truncate=false`, 1024차원/유한·비영 검증, `prompt_eval_count` |
| `backend/app/rag/store.py` | 승인 전 자료 staging, 원본/허가/전처리/분류/청크/벡터 digest, PostgreSQL pgvector exact cosine, 학년·하위 분류 필터 |
| `backend/app/rag/ranking.py` | 전체 적격 후보 내 BM25(한국어 어절+음절 bigram), dense top20 + sparse top20, RRF(k=60), 질의 토큰 커버리지 기반 재정렬, 최대 5 |
| `backend/app/rag/service.py` | 기존 `EducationSearch`, `EvidenceList`, `Citation` 계약 연결, 교육 모드만, 승인 활성 인덱스 조회 및 반환 전 재조회, 인용 메타데이터 대조 |
| `backend/app/rag/evaluation.py` | 독립 정답 문서 버전 기준 Hit@5·Recall@5·Precision@5·MRR@5, dataset hash 및 평가 기록 |
| `scripts/task10_rag.py` | 운영자 전용 CLI: 모델 확인, staging 생성, 평가, DB 집계; 승인/활성화/회수 명령 없음 |
| `scripts/verify_task10_db.py` | 일회용 PostgreSQL 합성 데이터 롤백 검사, 실제 모델 불필요 |

청킹은 초기 1800 UTF-8 바이트/180바이트 중첩으로 선택했다(조정 가능). 500–800토큰/50–100토큰은 설계 목표이며 실제 모델별 길이 분포 미검증이다. 바이트를 토큰이라고 속이지 않고 `/api/embed`의 실제 단일 입력 `prompt_eval_count`를 DB에 기록한다. 800 초과·누락이면 전체 작업 실패, 작은 문서는 짧은 청크 허용. 원본 PDF 페이지/절 또는 HWPX section의 추출 문자 offset을 저장하며, 시각적 표/그림의 정확한 위치나 문맥 보존을 자동 보장하지 않는다. 승인된 교육 전용 자료만 대상으로 하고 응급 대응 행동 절차가 섞인 원문은 현재 전체 파일 입력으로 사용할 수 없다. 필요하면 권리 담당자가 승인한 별도의 교육 전용 원본을 확보해야 한다.

BGE-M3 dense 정확 검색(최대 적격 청크 10,000)과 Python BM25를 결합한다. GIN/ts_rank를 BM25라고 부르지 않는다. 형태소 분석기 및 학습된 cross-encoder reranker는 미도입; 어휘 일치 재정렬은 초기 구현이다. ANN/HNSW는 평가 이후 별도 마이그레이션. 검색 품질, 5초 도구 타임아웃, GPU·동시성 성능은 미검증. Ollama digest 전후 확인은 동시 모델 교체에 대한 완전한 원자적 고정이 아니다. 운영 시 다운로드/교체 권한 분리 및 이미지와 모델 digest 고정이 필요하다.

## 실제 DB와 단계별 실행

Windows PowerShell 또는 Linux에서 프로젝트 루트, TASK-05의 Python/Docker 환경을 준비한다. 실제 학생 계정 없이 개발 DB를 사용한다. 현재 Alembic head `0004_learning_runtime`, 85개 테이블, 기존 50개 HTTP 작업 유지. RAG 기존 7개 업무 테이블 재사용(TASK-03에서 신규 설계된 것), 추가 마이그레이션 없음. 기존 과거 프로젝트 코드는 재사용하지 않는다.

```
python scripts/init_env.py
docker compose up -d --build
docker compose --profile ai up -d ollama
docker compose exec -T ollama ollama pull bge-m3
docker compose exec -T ollama ollama list
```

`ollama list`의 짧은 ID를 digest로 사용하지 말고 `/api/tags` 응답의 전체 64자리 digest를 확인한다(컨테이너 내부 로컬 네트워크에서만):

```
docker compose run --rm --no-deps api python -c "import httpx; print([(x['name'],x['digest']) for x in httpx.get('http://ollama:11434/api/tags',timeout=10).json()['models']])"
```

`.env`에 `RAG_EMBEDDING_DIGEST=<실제 bge-m3 전체 digest>` 기록. 기존 `.env`는 init_env가 덮어쓰지 않으므로 직접 추가한다. 이후 실제 모델 probe:

```
docker compose run --rm --no-deps api python -m scripts.task10_rag probe-model
```

실제 통합 검사(빈 일회용 DB, 합성 텍스트·벡터; 실제 BGE-M3는 위 별도 probe):

```
docker compose run --rm --no-deps api python -m scripts.verify_task10_db
```

위 두 명령은 이 작성 환경에서 실행하지 못했다. 기대 결과를 실측 결과로 보지 않는다. 개발 컨테이너에 PDF/HWPX 파서 의존성을 포함했으나 실제 이미지 빌드·설치 및 HWP 변환기는 여전히 미검증이다.

## 공식 자료 확보 이후 비공개 인덱스 만들기

1. TASK-09 가이드에 따라 **신규 공식 원본**과 파일별 가공·임베딩 허가를 확보한다. 자료를 실제로 확인한 저작권·교육 담당자가 권리 증빙 및 교육 전용 범위를 기록한다. 이 CLI의 JSON 검사는 허가의 법적 진실성이나 전문가 자격을 자동 판정하지 않는다. 서명된 승인·RBAC는 TASK-14. 긴급 절차는 별도 규칙 저장소로 유지한다.
2. 공식 학년별 대·중·소분류를 실제 원본과 대조하고 DB에 등록한다. 지금 TASK-09 후보 CSV는 공식 확정 트리가 아니므로 자동 등록하지 않는다. 실제 카테고리 UUID와 학년을 연결하고 추출 순서 및 페이지를 검토한다. 필요하면 TASK-09 보완부터 수행한다.
3. 호스트의 격리 Python 개발 환경에서 TASK-09 `extract` 명령을 실행해 `data/processed`에 추출본을 생성한다. `python -m scripts.task10_rag hash-extraction data/processed/<실제파일>.json`으로 JSON 정규화 digest를 확인한다. 실제 원본 SHA-256과 별개의 값이다.
4. `RAG_PERMISSION_TEMPLATE.json`을 복사해 `data/raw/`에 실제 허가 기록을 만든다. TASK-09 허가 필드와 동일한 `evidence`, `reviewed_by`로 원본을 다시 추출하므로 hash가 달라지면 중단한다. `allow_private_embedding`, `scope=education_only`, `contains_emergency_procedures=false`, `embedding_evidence`, `mapping_evidence`, `prepared_sha256`, `category_ids_by_grade`가 필요하다. 권리와 분류를 임의로 채우지 않는다.
5. `STAGING_MANIFEST_TEMPLATE.json`을 복사해 `data/raw/manifest.json`을 작성한다. 원본, 권리 기록 및 평가셋은 Git 제외 경로에만 보관. 기존 TASK-09 source_id를 사용하며 미등록 새 출처는 먼저 TASK-09 목록과 증빙을 확장한다. 원본/허가 변경 시 새 파일을 준비한다.
6. 아래 명령은 기본으로 manifest JSON 읽기만 하는 dry-run이다(원본/모델/DB 검사는 `--apply`에 수행). 운영자용 overlay는 비공개 파일을 읽기 전용으로 마운트한다. 모델과 DB가 준비되고 권한·분류가 확인되었을 때만 `--apply`를 추가한다.

```
docker compose -f docker-compose.yml -f docker-compose.rag.yml run --rm --no-deps api python -m scripts.task10_rag stage data/raw/manifest.json --release 1
```

새 release 번호는 이미 존재하면 실패한다. 원본 재추출·모델 임베딩 후 한 DB 트랜잭션에서 후보 및 RAG 7개 테이블을 기록하며 오류 시 rollback한다. 기존 초안과 정확히 일치할 때만 재사용한다(이 신규 프로젝트 내부의 동일 파일만 해당). 분류나 청크가 변경되면 기존 버전을 조용히 덮어쓰지 않는다. TASK-09의 원본 해시별 논리 ID 구조를 유지하므로 갱신된 파일은 새 문서 ID로 관리되며, 논리 문서의 계보·승인/회수 및 atomic active 전환은 후속 개발이다. 출처가 이미 verified/revoked이면 TASK-09 candidate 등록이 실패할 수 있다. 실제 갱신 및 회수 워크플로는 TASK-14 구현 전 수동 우회하지 않는다.

## 검색·평가

`RagStore`는 staging 평가와 공개 조회를 분리한다. 공개 쿼리는 `public_rag_candidates`와 passed extraction, active index 승인자/승인시각, 학년/분류, manifest 무결성 및 실제 출처를 확인한다. 결과 반환 직전 재조회하지만 동시 회수와 최종 LLM 답변 전송까지 원자적으로 보호하지는 않는다. TASK-11 응답 직전 다시 검증하고 TASK-14 회수·승인 잠금·DB 권한 분리·캐시 무효화를 구현해야 한다. `EducationRetrieval.search()`는 후속 도구용 내부 adapter로 현재 기본 플래그 및 앱 개발 정책에서 차단된다. `actor_authorized`는 신뢰된 서버 인증/인가 계층에서만 넣어야 하며 사용자 요청 필드가 아니다. `validate_citations()`는 인용 메타데이터 일치만 확인하며 답변의 의미·사실성·긴급 안전성을 보장하지 않는다.

독립 담당자가 질문, 학년, 카테고리 UUID, 정답 문서 version UUID를 검수한 후 `EVALUATION_TEMPLATE.json`을 복사해 private `data/raw/eval.json` 작성. 실제 질문에 개인정보 금지. 합성 데이터셋은 `kind=synthetic`으로만 사용하고 평가 DB `result=invalid`로 표시(수치 계산은 가능하지만 승인 근거 아님). `reviewed_candidate`도 자동 공개 승인하지 않는다. 평가 대상 staging release는 해당 모델 digest를 사용해야 한다.

```
docker compose -f docker-compose.yml -f docker-compose.rag.yml run --rm --no-deps api python -m scripts.task10_rag evaluate <index_uuid> data/raw/eval.json --apply
docker compose run --rm --no-deps api python -m scripts.task10_rag status
```

문서 버전 수준 정답 집합과 상위 5개 청크의 문서 ID를 비교한다. Hit@5는 적어도 한 정답 문서가 등장한 질문 비율, Recall@5는 고유 정답 문서 회수율, Precision@5는 적중한 고유 정답 문서 수/5(결과가 적거나 중복 청크면 감점), MRR@5는 첫 적중 순위의 역수 평균. 별도 청크 정답·근거 일치/안전성 평가가 필요하다. 교육 Hit@5 목표 ≥90%이나 실제 공식 데이터·검수된 평가셋·BGE-M3 실측이 없으므로 결과 **NOT_TESTED**이다. 어떤 테스트 수치도 실제 교육 정확도로 사용하지 않는다.

## 구현 검증 범위와 출처

Ollama 공식 API 문서 확인(2026-12-12): https://docs.ollama.com/api/embed (input, truncate, embeddings, prompt_eval_count), https://docs.ollama.com/api/tags (model digest). 실제 환경의 모델 지원과 GPU 호환은 검증되지 않았다. 상세 실행 결과는 `VALIDATION_TASK10.json`과 `docs/TASK10_REPORT.md` 참고.
