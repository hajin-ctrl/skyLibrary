# TASK-05/06 개발 환경 및 실행 방법

이 패키지는 **개발 전용**이다. 실제 사용자 배포, 교육/AI/긴급 대응, 계정 가입, 운영 서버 구성은 아직 하지 않는다. TASK-03 SQL은 설계 원본으로 유지하고, TASK-06의 Alembic revision `0002_business_schema`가 동결된 스키마와 초기 참조 데이터를 적용한다. `/api/v1/health`는 liveness, `/api/v1/ready`는 내부 DB 준비 상태이며 DB 미준비 시 503이다. Nginx는 health 외 모든 요청을 차단한다. 개발용 DB 참조 조회는 내부 API에서만 가능하다.

## 필요한 개발자 프로그램
- Python 3.12.x (Windows Python Launcher `py -3.12` 지원), Git, VS Code 등.
- 전체 스택: Docker Desktop + WSL2(Windows) 또는 Docker Engine + Compose v2(Linux). Compose는 `service_completed_successfully`, profiles, --wait 지원 필요. GPU override는 Compose 2.30 이상 및 NVIDIA runtime 필요.
- Android: Android Studio, JDK 17, SDK platform 35/build-tools 35.0.0, Gradle 8.9. `android/`를 Android Studio에서 열고 Gradle 8.9 설치 경로를 선택하거나 PATH에 추가한다. 공식 Gradle wrapper JAR는 미포함(실행 환경 부재); 설치 후 `gradle wrapper --gradle-version 8.9 --distribution-type bin`으로 공식 wrapper 생성 가능. 다운로드/해시/Gradle 빌드 미검증.
- AI 모델은 디스크·RAM을 많이 사용한다. 처음에는 CPU 개발 모드; NVIDIA Linux GPU override 선택. 실제 GPU 모델 실행은 환경 확보 후 검증한다.

## Windows PowerShell (프로젝트 루트에서 실행)
```powershell
py -3.12 --version
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\setup_dev.ps1
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\start_api_local.ps1
```
마지막 스크립트는 포그라운드 로컬 FastAPI 서버이며 Ctrl+C로 종료한다. 별도 PowerShell에서 `Invoke-RestMethod http://127.0.0.1:8000/api/v1/health`. DB 미설정 로컬 환경에서 `/ready` 503은 예상 결과이다. 가상환경 활성화 없이 가상환경 Python을 직접 실행한다.

전체 개발 컨테이너 방식(위 로컬 서버를 먼저 종료):
```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\start_dev.ps1
docker compose ps -a
Invoke-RestMethod http://127.0.0.1:8000/api/v1/health
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\pull_models.ps1
docker compose --profile ai --profile workers up -d --build
docker compose exec -T api python -m scripts.probe_dependencies
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\stop_dev.ps1
```

## Linux (프로젝트 루트)
```bash
bash scripts/setup_dev.sh
bash scripts/start_api_local.sh
# Ctrl+C 후 Docker 방식 사용
bash scripts/start_dev.sh
docker compose ps -a
curl --fail http://127.0.0.1:8000/api/v1/health
bash scripts/pull_models.sh
docker compose --profile ai --profile workers up -d --build
docker compose exec -T api python -m scripts.probe_dependencies
bash scripts/stop_dev.sh
```
Linux GPU 선택: `docker compose -f docker-compose.yml -f infrastructure/docker/compose.gpu.yml --profile ai up -d ollama` 후 같은 `-f` 조합으로 AI 스택을 실행한다. GPU 설정은 미검증. Ollama `latest`는 개발 편의를 위한 변경 가능 태그(재현성 보장하지 않음), 실제 실행 시 이미지 및 모델 digest를 기록하고 운영 전 검증된 버전으로 고정한다.

## DB 및 작업 큐 확인 (Docker 실행 후)
```bash
docker compose exec -T postgres psql -U skylibrary_dev -d skylibrary_dev -v ON_ERROR_STOP=1 -c "SELECT '[1,0]'::vector <=> '[1,0]'::vector;"
docker compose exec -T redis redis-cli ping
docker compose exec -T api python -m alembic -c backend/alembic.ini current
docker compose exec -T ai-worker celery -A backend.app.workers.celery_app:app inspect ping -d ai@$(docker compose exec -T ai-worker hostname)
```
마지막 명령은 Bash 예시(Windows는 `docker compose exec -T ai-worker celery -A backend.app.workers.celery_app:app inspect ping` 사용). `psql` 기본 사용자명/DB명은 .env와 일치해야 한다. DB 확장 생성, Redis PING, embedding 차원/LLM 응답은 실제 환경에서 `probe_dependencies`로 확인한다. 큐에는 합성 probe만 정의. 개인정보/위치/대화는 넣지 않는다. scheduler는 개발 heartbeat만 실행하며 실제 자동 카드뉴스 수집 없음. Redis는 개발용 비영속/비공개. DB 및 모델 볼륨은 stop 시 유지; 자동 볼륨 삭제 금지. `.env` 수정으로 기존 DB 비밀번호가 바뀌지 않으므로 기존 볼륨의 자격증명은 별도 관리한다.

## Android 개발용 APK 빌드 (미검증)
Windows: `powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\build_android.ps1`
Linux: `bash scripts/build_android.sh`
출력 예상: `android/app/build/outputs/apk/debug/app-debug.apk` (빌드 성공 시에만 존재). Android Emulator에서 10.0.2.2:8000으로 host 개발 health API 접근. 기본 포트 8000 사용. 실제 갤럭시 외부 인터넷 연결 및 운영 주소는 TASK-15/16/19에서 HTTPS로 설정하며, 현재 emulator 설정은 실제 사용자 APK 요구사항을 충족하지 않는다. Release variant는 비활성. Debug에서 emulator host만 HTTP 허용, release 기본 설정은 cleartext 거부. Room/WorkManager는 의존성만 추가, 오프라인 대응 DB 미구현.

## 환경변수와 보안
`python scripts/init_env.py`는 기존 .env를 덮어쓰지 않으며 개발 PostgreSQL 비밀번호 및 JWT 후보 비밀값만 생성. 실제 운영 키/공공 API 키는 채우지 않는다. Compose 내부에서 DB/Redis/Ollama DSN을 재정의한다. JWT 값은 아직 사용하지 않는다. APP_ENV=development 및 서비스 공개 플래그 false 강제. .env/키/백업/APK는 Git 제외. DB/Redis/Ollama 포트를 외부에 공개하지 않는다. Nginx는 loopback HTTP 개발용; TLS/운영 ACL/egress/backup/권한 분리는 TASK-16. Docker compose config 전체 출력에 비밀번호가 포함될 수 있으므로 `--quiet`만 사용하고 .env를 공유하지 않는다. 개발 계정은 extension 생성용 높은 DB 권한을 가지며 운영 계정으로 사용 금지.

## 검증
- `scripts/check_dev.ps1` 또는 `bash scripts/check_dev.sh`: 의존성, 테스트, 계약, migration head 검사.
- `.github/workflows/ci.yml`: Python, Docker/pgvector, Android debug 빌드 jobs. GitHub Actions 실제 실행은 미검증, 자동 운영 배포 없음.
- 계약 OpenAPI: `docs/api/openapi.yaml`은 설계 계약이며 runtime Swagger가 아니다. 실제 구현은 TASK-06부터.
- 버전 참고: Android AGP 8.7 https://developer.android.com/build/releases/agp-8-7-0-release-notes ; Kotlin Gradle https://kotlinlang.org/docs/gradle-configure-project.html ; Compose compiler https://developer.android.com/develop/ui/compose/setup-compose-dependencies-and-compiler ; pgvector https://github.com/pgvector/pgvector . 직접 의존성 후보 핀은 requirements.txt; clean Python 3.12 환경 설치 및 transitive lock/취약점 점검은 아직 미수행. 최신 버전 보장 아님.
