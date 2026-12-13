# 중앙 서버·장애 대응·배포 설계

## 1. 배포 토폴로지
초기 단일 GPU Ubuntu 호스트(8 vCPU, 32GB RAM, SSD 100GB, VRAM 16GB 권장 출발점)는 명세의 가정이며 모델/동시성 보장 아님. Docker Compose 서비스: nginx, api, postgres(pgvector), redis, ollama, ai-worker, content-worker, scheduler, migrate(일회성). 서비스별 CPU/RAM/timeout 제한, GPU는 Ollama에 제공. 네트워크 edge(Nginx/API), internal(API/DB/Redis/Worker/Ollama), 허용된 외부 요청만 egress. volumes: postgres, ollama, 비공개 콘텐츠, 백업은 별도 접근제어 저장소. Redis는 영구 원본 데이터가 아님. 개발/스테이징/운영 별도.

배포 순서: 환경/키 확인 → DB/Redis → Alembic 1회 실행 및 스키마 확인 → Ollama 모델 pull/digest 확인 → API/Worker/Scheduler → 콘텐츠 승인 버전과 인덱스 준비 → Nginx TLS → smoke test → 운영 서버 주소 적용 Release APK. 기존 DB를 파괴하는 자동 초기화 금지. CI는 테스트·비밀·의존성·이미지 검사, 스테이징 배포/검증 후 운영 승인. 이전 이미지 및 호환 마이그레이션으로 롤백; 비가역 migration은 백업/복구 검증 및 명시적 승인. APK 버전 하위 호환, 강제 업데이트가 긴급 로컬 접근을 막지 않음.

## 2. 장애별 처리
| 장애 | 사용자 경로 | 서버 복구/검증 |
|---|---|---|
| 인터넷 없음 | 기본 긴급 화면/승인 번들/전화 화면, 온라인 기능 오류 | 연결 회복 후 학습 기록만 동기화 |
| Nginx/API 중단 | 앱 긴급 로컬, 일반 오류 및 재시도 | health, restart, 이전 정상 배포 |
| AI 모델 중단/과부하 | 일반 AI 일시 불가, 검수된 긴급 경로 독립 | 큐 한도/timeout/circuit breaker, 모델 재시작 |
| DB 장애 | 신규 기록 실패 명시, 로컬 임시 기록, 긴급 로컬 | 쓰기 중단, backup restore, 무결성 검사 |
| Redis 장애 | 비필수 cache 우회, 안전한 rate limit 불가 작업은 중단 | broker 복구, DB job/outbox 재발행 |
| 공공 API 오류/쿼터 | stale/unknown 명시, 시간 표시, 조회 실패 ≠ 경보 없음 | backoff/jitter/circuit breaker, 제한 확인 |
| 위치 권한 거부 | 수동 지역 선택, 긴급 UI 유지 | 좌표 요청하지 않음 |
| 콘텐츠 미승인/회수 | 조회 차단, 관련 승인된 대체 또는 정보 부족 | release pointer/캐시 무효화 |
| 번들 서명 실패/만료 | 승인·유효 번들만 사용, 없으면 기본 UI | 갱신 재시도, 서명/키 확인 |
| 메일 발송 실패 | 인증 대기/재시도, 계정 생성 완료로 처리 금지 | 발송 job 제한·재시도 |
| 스케줄러 중복/중단 | 마지막 갱신 시각 표시, 카드 부족 시 실제 수량 | single scheduler+DB unique job_key, idempotent worker |
| 서버 전체 손실 | 앱 긴급 로컬, 온라인 중단 표시 | 별도 백업 저장소에서 복원 및 공개 콘텐츠 재검증 |

## 3. 시간·동시성·갱신 초기 목표
수치는 용량 테스트 전 초기 제안값. 일반 API P95 500ms(캐시/DB 기반 읽기, 외부 네트워크 제외); 공공 upstream connect 2초/read 3초, 멱등 읽기 최대 1회 제한 재시도(전체 deadline 적용). AI 일반 job 접수 1초 목표, 검증된 전체 답변 P95 30초 목표, 60초 전체 deadline 제안. 초기 AI 동시 실행 1~2(실측 전 보수적), 대기열 20, 초과 429/503. 긴급 기본 화면 로컬 1초 목표, 모델/큐/인증과 독립. 긴급 보조 분류가 늦으면 즉시 기존 기본 화면 유지. 비긴급 작업 실패 시 재시도 제한, 부작용 있는 작업 멱등성 검사.

| 데이터 | 초기 갱신/TTL 제안 | stale/실패 |
|---|---|---|
| 재난문자 | 1~5분 | 최신성 미확인 명시 |
| PM 농도 | 30~60분 | 관측/수집 시간 구분 |
| 주의보/경보 | 5~10분 | 경보 없음으로 대체 금지 |
| AED/대피시설 | 24시간 | 운영 상태 unknown 별도 |
| 감염병 | 하루 1~2회 | 게시일 및 공식 출처 |
| 영상 링크 | 하루~주 1회 | 비정상 링크 검수 대기 |
| 공식 RAG 자료 | 주 1회 | 변경본 검수 후 공개 |
| 카드뉴스 | KST 일 1회 배치로 3개 목표 | 부족 시 승인된 실제 수량 |

실제 공급자 쿼터/갱신 주기/이용약관 우선; TASK-12 확정. 위치 정밀 좌표 기반 cache key 금지 또는 개인정보 검토된 지역 단위 키만. negative cache와 upstream 실패 구분.

## 4. 관측성, 백업 및 복구
/health는 프로세스 생존, /ready는 일반 API DB/migration 등 필수 준비 상태. AI/공공데이터는 별도 기능 상태로 표시하여 일부 장애가 정상 일반 서비스까지 차단하지 않게 한다. 공개 health 상세 스택 금지. Prometheus/Grafana 도입은 TASK-16; request_id/job_id, 지연, 오류율, 큐 길이, GPU/VRAM, DB pool, 데이터 freshness, 콘텐츠 공개 오류 등 수집, 개인정보 제외. 경보 담당자/연락 체계는 확보 필요.
초기 RPO 24시간, RTO 4시간, 월 가용성 99.5% 목표(실제 SLA 아님). 매일 암호화 DB 백업 및 콘텐츠/manifest/설정 버전 별도 백업, 다른 장애 도메인에 저장, 월별 복원 연습 제안. 임베딩/원본 버전 검증 후 검색 재개. 회수/삭제 기록 복원 재적용. 서버 장애 시 긴급 로컬 UI는 유지되나 최신 위치/재난 정보 보장 불가.

## 5. 배포 및 APK
Debug/Release build flavor 분리, 운영 주소 빌드 설정, package name/minSdk/targetSdk 확정은 TASK-15/19(배포 시점 정책 검토). Release 서명 키 안전 보관 및 복구, 공식 HTTPS 다운로드, APK SHA-256, versionCode 증가, /app/version으로 최소 지원/권장 버전, 서버 API 호환 검증. 출처별 설치 권한은 사용자 단말 정책에 따름. 운영 URL 예시는 실제 도메인이 아님. 최종 검증은 LTE/5G 및 다른 Wi-Fi 실기기에서 별도 개발 프로그램 없이 수행.
