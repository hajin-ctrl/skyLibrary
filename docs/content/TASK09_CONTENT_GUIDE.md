# TASK-09 신규 공식 콘텐츠 조사 및 비공개 구축 가이드

기준: 2026-12-12 KST. TASK-08을 기반으로 작성. 기존 프로젝트의 자료, 가공 RAG, 영상 목록 및 퀴즈를 재사용하지 않았다. 이 패키지는 검수 전 개발자용이며 학생 또는 공개 GitHub 저장소에 그대로 배포하지 않는다(퀴즈 답안 및 검수 전 초안 포함). 실제 운영 기능 플래그는 변경하지 않는다.

## 산출물과 현재 범위

- `data/candidates/sources.json` — 공식 게시물에 기반한 출처 메타데이터 26행(고유 기관+URL 22건; 5개 학년 자료집은 같은 게시물을 사용). 날짜는 실제 게시물의 작성/수정/제작년도를 구분한다. 일부 날짜는 확인하지 못해 null로 기록했다. `asset_url`은 공식 페이지에서 확인한 첨부 주소다. 원본 다운로드 성공과 동일하지 않다.
- `data/candidates/contents.json` — 공식 영상 상세 페이지 외부 링크 후보 12건(학년 후보 연결 16건), 신규 창작 퀴즈 5묶음 10문항(학년군별 2문항), 선택형 모의훈련 5개(각 3노드, 총 15노드). 실제 영상 본편/재생, 정답 근거 및 교육 적합성 전수 검수 전. 영상 제목은 일부 간략화한 표시용 제목이며 공식 제목은 연결 페이지에서 재확인한다.
- `data/candidates/taxonomy_candidates.csv` — 5개 학년군 × 7대 영역의 대분류 확인용 후보 35행과 게시물 분류 힌트 16행. 정확한 중·소분류 계층 및 학년별 전체 내용체계표가 아니다. 한 개의 하위 라벨만 확인되면 leaf를 비워 둔다. 실제 공식 트리 등록은 보류.
- `data/candidates/coverage.csv` — 35개 학년×영역 조합별 후보 존재 여부. 영상 있는 조합 15/35, 영상·퀴즈·훈련 중 하나 이상 있는 조합 16/35. 나머지 19개는 후보 없음. 후보 존재는 완전한 교육과정 수록을 의미하지 않는다.
- `data/candidates/emergency_candidates.json` — 15개 조사 대상, 출처 후보, 확인이 필요한 상황 정보. 행동·금지 행동·분기 미작성, 실행 적격 false. 진료/구조 지침으로 사용 금지. 실제 대상별 문서 절과 내용은 전문가가 확인해야 한다.
- `data/raw`, `data/processed` — 초기 비어 있음(.gitkeep만). 원본 첨부 미확보로 본 ZIP에 공식 PDF/HWP/영상 바이트, RAG 청크/임베딩/공개 인덱스가 없다.

## 출처 확인 및 이용조건

- 2025-08 개정 표준안 전체 내용체계표: https://www.schoolsafe24.or.kr/front/rpstr/selectRpstrInfo.do?menuSn=185&rpstrPstSn=4885&upperMenuSn=148 (작성 2025-08-29, 수정 2025-11-06).
- 2025-08 보완 교육자료집: https://www.schoolsafe24.or.kr/front/rpstr/selectRpstrInfo.do?menuSn=185&rpstrPstSn=4886&upperMenuSn=148 (작성 2025-08-29, 수정 2026-07-28). 게시물에서 고등 자전거 및 초3~4 탈것 안전 변경 안내를 확인. 5개 학년 첨부 목록 확인. 실제 원본 판본 및 전체 분류를 확인한 것이 아니다. 2026년 현재 찾은 자료 중 신규 개발 기준으로 선택했으며 이후 개정이 없음을 보장하지 않는다.
- 중앙회 저작권 정책: https://ssif.or.kr/guide/copyright.php — 무단 복제·배포·변경 제한, 수익 목적 등 사전 협의 필요. 각 게시물의 별도 이용조건 및 제3자 권리 확인 전 원문/영상 복제, RAG 가공 및 재배포를 허용하지 않는다.
- 안전한TV 어린이 교통안전: https://www.safetv.go.kr/base/video/view?idx=2941&menuLevel=2&menuNo=11&playlistManagementIdx=&searchCategory=6 (2026-02-12, 대본/설명 확인, 본편 재생 미확인). 공공누리 4유형 표시 및 개인 채널 재업로드 제한 안내. 화재 영상도 4유형 표시 확인. 외부 링크 후보만 기록.
- 질병관리청 2025 심폐소생술 가이드라인: https://www.kdca.go.kr/injury/biz/injury/recsroom/ruleNdManual/ruleNdManualView.do?no=213 (2026-01-29 작성, 2026-02-09 수정, 정정 파일 안내 확인). 공공누리 4유형 표시. 앱/RAG 가공 이용 허가를 임의 추정하지 않는다. 2024 제작 CPR 영상의 최신 지침과의 일치 확인 필요.
- 학교 재난훈련 매뉴얼: https://www.schoolsafe24.or.kr/front/rpstr/selectRpstrInfo.do?menuSn=185&rpstrPstSn=4683&upperMenuSn=148 — 2024 제작 표기 및 학생용 첨부 존재 확인.
- 행정안전부 저작권 정책: https://mois.go.kr/frt/sub/a08/copyrightPolicy/screen.do — 전부 권리를 보유한 저작물의 자유이용과 개별 저작물의 제한을 구분해야 한다. 중앙부처 출처라는 이유로 모든 자료의 가공 허가를 추정하지 않는다.

총 26행 중 4유형 표시 확인 3행(안전한TV 2, CPR 1), 개별 가공·재배포 이용조건 미확정 23행. 모든 행 공개 보류. 영상 중 오래된 직업안전 후보(2021 제작, 2023 게시)는 최신 대체 영상 확보 전 보류. 초1~3 영상은 E12만 연결 후보로 표시; 초4~6은 E56만 연결 후보. 초등 전반 대상 자료도 상세 연령 적합성 검수 필요. 공개 권한이 확정될 때까지 원문·동영상·스크립트·자막을 복제하지 않는다. 퀴즈·모의훈련 초안은 공개 페이지의 사실/주제를 참고한 신규 문장으로 작성했으며 공식 문제·공식 해설이 아니다. 최종 권리·교육·안전 검수 필요.

## 전처리·검수·등록 순서

1. `python -m scripts.task09_content validate`로 출처/후보/분류·커버리지/정답·그래프 구조 검사. 기본 `register`는 dry-run이다.
2. 위 공식 게시물에서 필요한 **신규 원본**을 직접 확보한다. 이번 환경에서 전체 체계표 PDF 및 학년별 첨부 5개 링크를 열었으나 모두 접근 실패했고 로컬 다운로드 요청도 연결 오류였다. 다운로드 우회나 이전 파일 재사용 금지. 이용 허가·최신 개정·파일 종류 확인 후 격리된 개발자 저장소에만 원본을 보관한다. PDF/HWP/HTML 및 첨부 ZIP 내의 권한 확인된 파일은 `data/raw`에 저장. ZIP 자동 해제하지 않음(경로 조작/압축폭탄 및 저작권 위험); 신뢰된 격리 환경에서 파일을 확인한다.
3. 해시 확인: Windows `Get-FileHash .\data\raw\파일.pdf -Algorithm SHA256`, Linux `sha256sum data/raw/파일.pdf`. `PERMISSION_TEMPLATE.json`을 복사하여 `data/raw/permission.json` 등에 실제 source_id, 원 URL, 실제 sha256, 허가 범위와 근거, 확인 담당자를 기록. 임의 값이나 빈 값으로 통과시키지 않는다. 허가 기록은 내부 운영자의 증빙이지 법적 이용허락 자동 확인이 아니다. 원문 가공/RAG 활용 및 공개 이용조건을 별도로 확인해야 한다.
4. 파서 설치: `python -m pip install -r backend/requirements-content.txt` (기존 개발 환경에서). `python -m scripts.task09_content extract std data/raw/authorized.pdf data/raw/permission.json` 실행. 실제 파일 해시/출처/허가 기록 일치가 필요. PDF는 페이지별 텍스트, HTML은 스크립트 등을 제외한 텍스트, HWPX는 section XML, HWP는 별도 `hwp5txt` 사용. HWP 변환기는 미설치/미검증; 페이지 매핑 없음. PDF 스캔·빈 페이지는 실패로 분류, 이미지/표/도형과 추출 순서를 사람 검수. 실패는 `data/processed/failures/`에 원문 없이 기록. 파서는 인터넷이 차단된 격리된 운영자 환경에서만 사용한다. 복잡한 문서/악성 파일 분석 및 리소스 제한은 별도 구축 필요.
5. `python -m scripts.task09_content hash v-road` 로 후보 SHA-256 확인. `REVIEW_TEMPLATE_VIDEO.json` 또는 `REVIEW_TEMPLATE_GENERAL.json`을 복사하고 실제 근거, 담당자, 해시를 작성한 뒤 `python -m scripts.task09_content review data/raw/review.json`. 결과는 HOLD / REJECT_CANDIDATE / READY_FOR_INDEPENDENT_REVIEW 중 하나이며 **모두 UNPUBLISHED**. 긴급 후보에는 expert_protocol, branches, prohibitions 필드를 추가하고 모두 PASS여도 HOLD 유지. 자료별 독립 전문가·저작권 담당자 승인 및 실제 DB 리뷰/공개 API는 TASK-14 이후. 이 CLI는 관리자 RBAC/전자서명된 승인 시스템이 아니며 승인 권한을 부여하지 않는다. 원본, 후보, 검수 기록, 공개 자료를 분리한다.
6. 실제 DB 등록은 승인 전 초안만 처리한다. 같은 ID/해시 입력은 재등록 없이 유지하고, 내용이 바뀌면 충돌로 중단(새 버전·회수 절차는 후속 작업). `content_sources`는 candidate, `content_versions`는 sealed_at=NULL. `content_publications`, `content_reviews`, `video_validation_logs` pass, RAG index 및 emergency 실행 테이블에는 쓰지 않는다. 공식 taxonomy 미확정으로 `education_categories`, `content_category_mappings`도 건드리지 않는다(기존 분류 API가 직접 조회하기 때문). `content_grade_mappings`에는 후보 연결만 저장. 최종 DB 공개는 별도 승인 워크플로에서만 가능.
7. 원본까지 DB에 등록하려면 별도 권한의 개발 DB에 연결된 격리 Python 환경에서 `extract ... --register` 실행. RAG 원본 경로·해시·출처와 비공개 버전 저장, `extraction_status=pending`으로 둔다. 전처리 결과는 파일로 관리하며 rag_chunks/embeddings를 쓰지 않는다. 실제 토크나이저·청킹·검색은 TASK-10. DB에 등록 후 원본 및 처리본 보존 경로를 유지해야 한다. Docker 기본 컨테이너에 원문을 복사하지 않으므로 원문 등록을 위한 별도 격리 환경의 DSN/스토리지 연결을 준비해야 한다.

## Windows/Linux Docker DB 후보 등록

새로운 일회용 개발 DB에서만 테스트하고 실제 학생 계정을 쓰지 않는다. Docker Desktop 실행 후 프로젝트 루트에서 기존 TASK-08 실행 가이드에 따라 환경 준비 및 `docker compose up -d --build`. Alembic head `0004_learning_runtime` (85개 테이블); 변경 없음. 아래 새 overlay는 API one-off 컨테이너에 후보 JSON/CSV를 읽기 전용으로 마운트한다. 외부 포트 공개하지 않는다.

```
docker compose -f docker-compose.yml -f docker-compose.content.yml run --rm --no-deps api python -m scripts.verify_task09_db
```

실제 PostgreSQL에서 빈 DB 확인 → 후보 등록/재등록 → 공개 조회 차단 → 전체 rollback 검사. 이 스크립트 자체는 이번 환경에서 PostgreSQL을 실행하지 못해 미검증이다. 먼저 실행하여 확인할 것. 영구 후보 등록은 이후 별도 개발 DB에서만 수행:

```
docker compose -f docker-compose.yml -f docker-compose.content.yml run --rm --no-deps api python -m scripts.task09_content register --apply
```

예상 결과: 초안 22건, 기관+URL 출처 22개, 긴급 연구 큐 15개는 파일에만 유지. DB 실행 결과가 아님. 실제 DB 운영 권한 분리/동시 등록·회수·공개 정합성 확인 전 운영 사용 금지. `ENABLE_PUBLIC_CONTENT`, `ENABLE_ACCOUNT_REGISTRATION`, `ENABLE_AI_CHAT`, `ENABLE_CONTENT_SCHEDULE` 모두 false 유지. TASK-08의 기존 공개 제한과 사용자 인증/소유자 조건을 변경하지 않았다.

## 후속 통과 조건
- 전체 내용체계표 PDF 및 5개 학년 교육자료집 신규 원본 확보/원문 해시·판본·이용허가 확인. 페이지별 전체 대·중·소 분류 추출 후 사람 대조. 현재 35개 대분류 확인용 후보 외에는 확정하지 않는다.
- 각 세부 분류와 대상 학년을 기준으로 공공기관 영상 추가 검색, 본편 처음부터 끝까지 재생, 최신성·자막·권리·교육적합성 확인. 대체 영상 및 삭제 링크 관리.
- 퀴즈와 모의훈련을 교육 목표/근거 문장/절·페이지별로 연결, 사실·연령·안전 검수. 현재 5학년군 각각 2문항뿐이며 전체 과정을 커버하지 않는다.
- 긴급 지침의 행동/금지 행동/조건/질문·분기를 공식 절과 연결하고 전문가 검수. 임의 의료 안내 금지, 승인 전 실행 금지. 승인된 데이터로만 오프라인 번들/공개 인덱스를 구성.
- 실제 PostgreSQL, HWP 변환, 운영 스토리지, RAG 임베딩과 검색 평가, Android 재생, 법적 조건 및 공개 승인 검증.
