# TASK-21 실제 환경 재현 가이드 (개발 전용)

현재 제공한 ZIP에는 APK가 없으며, 공개 승인·실제 서버는 미확보이다. TASK19 NO_GO를 유지한다. 아래는 사용자 소유 PC/격리 서버에서 **직접 실행**할 절차로 이번 환경에서 설치/실행 성공한 것이 아니다. 실제 학생 계정, 공공데이터 키, 운영 서명키를 생성하지 않는다. 공식 자료·법적 동의·독립 검수 전 모든 운영 공개 flag false, Android Release variant 비활성 유지.

## 1. Windows 개발 PC (사용자의 VS Code/PowerShell)

Python 3.12 설치: https://www.python.org/downloads/ ; 설치 후 새 터미널에서 `py -0p` 및 `py -3.12 --version` 확인. Python Launcher가 없는 경우 공식 설치 프로그램으로 추가. 기존 깨진 `.venv` 재사용 금지, 새 이름의 가상환경 사용. 경로에 공백이 있어도 아래 명령은 동작하도록 상대 경로와 PowerShell 호출 연산자를 사용한다.

```powershell
py -3.12 -m venv .venv-task21
$Py = Join-Path $PWD '.venv-task21\Scripts\python.exe'
& $Py --version
& $Py -m pip --isolated install --index-url https://pypi.org/simple -r backend/requirements-dev.txt
if ($LASTEXITCODE -ne 0) { throw 'Clean install failed; do not proceed' }
& $Py -m pip check
if ($LASTEXITCODE -ne 0) { throw 'Dependency conflict' }
& $Py -m pytest -q backend/tests
if ($LASTEXITCODE -ne 0) { throw 'Backend tests failed' }
& $Py -m scripts.validate_api_contract
& $Py -m scripts.task21_environment
```

공식 PyPI에 후보 PyJWT 2.15.1, cryptography 51.0.1, pypdf 7.3.1 등록 확인(2026-12-13): https://pypi.org/project/PyJWT/2.15.1/ , https://pypi.org/project/cryptography/51.0.1/ , https://pypi.org/project/pypdf/7.3.1/ . 등록 여부와 설치/호환성/CVE 검증은 서로 다르다. clean 환경에서 재실행 후 결과를 보존한다. DNS/프록시 접근 실패시 학교/기관 네트워크 정책을 확인하고 TLS 검증을 끄거나 불명확한 미러에서 패키지를 설치하지 않는다. `pip-audit`를 별도 감사용 venv에 설치해 대상 venv의 site-packages를 검사한다. 취약점이 없다는 판정은 최신 감사 및 독립 검토가 필요한 상태다.

## 2. 실제 Android Debug 빌드

Android Studio 공식: https://developer.android.com/studio ; SDK Manager 또는 https://developer.android.com/tools/sdkmanager . SDK Platform 35, Build Tools 35.0.0, Platform Tools, Command-line Tools를 설치하고 약관은 사용자가 확인·수락. JDK 17(예: Temurin 공식 https://adoptium.net/), Gradle 8.9(https://services.gradle.org/distributions/gradle-8.9-bin.zip ; 공식 SHA-256 https://services.gradle.org/distributions/gradle-8.9-bin.zip.sha256 검증)를 설치. AGP 8.7의 Gradle 8.9/JDK17 호환: https://developer.android.com/build/releases/agp-8-7-0-release-notes . `JAVA_HOME`, `ANDROID_HOME`, `PATH`는 실제 설치 위치로 지정. Gradle wrapper jar는 현재 포함하지 않으며 공식 Gradle로 직접 실행. 가짜 wrapper 파일을 만들지 않는다.

```powershell
java -version
gradle --version
sdkmanager --list_installed
adb devices
Set-Location android
gradle --no-daemon assembleDebug lintDebug testDebugUnitTest
if ($LASTEXITCODE -ne 0) { throw 'Debug build failed' }
Get-FileHash app/build/outputs/apk/debug/app-debug.apk -Algorithm SHA256
```

위 APK가 실제 존재하고 서명·패키지 `kr.skylibrary.app.dev`를 확인한 경우만 개발 테스트에 사용한다. Debug를 Release로 변경하지 않는다. Android SDK의 `apksigner verify --verbose` 및 `aapt2 dump badging`으로 검사. `CALL_PHONE` 권한 금지. 에뮬레이터 기본 주소 `10.0.2.2`는 실기기 인터넷 주소가 아니다. 실제 허용된 비공개 HTTPS 서버 도메인이 있는 경우에만 `gradle --no-daemon assembleDebug "-PskyDebugBaseUrl=https://$env:SKY_TEST_DOMAIN/api/v1/"` (실제 값 필요). 사용자 동의 후 개발용 기기에서 `adb install -r ...`로 설치. 운영 배포는 하지 않는다. ADB 연결이 없으면 검사 미수행으로 기록한다. 실제 Room/WorkManager/Media3/WebView/지도/학습 재전송/MFA 화면은 기기에서 개별 검사하고 최신 승인 자료가 없으면 빈 상태를 검사한다. ACTION_DIAL은 전화 화면까지만, 실제 긴급기관 시험 전화 금지.

## 3. Ubuntu 비공개 중앙 스테이징 (실제 소유 서버 필요)

기존 `docs/deployment/TASK16_DEPLOY_GUIDE.md`를 따른다. 공식 Docker Engine Ubuntu: https://docs.docker.com/engine/install/ubuntu/ ; Compose plugin: https://docs.docker.com/compose/install/linux/ . 이 환경은 Debian 13이며 원격 Ubuntu 호스트가 아니다. 실제 호스트에서만 Docker 설치, 역할·방화벽·TLS 설정을 한다. 외부 원격 접속 없이 구성만 있는 상태를 운영 서버로 간주하지 않는다.

신규 전용 스테이징 디렉터리와 프로젝트를 생성하고 사용자/콘텐츠 없는 DB에서만 아래를 수행한다. `task16_stage.py init`은 운영 API 키/서명키가 아닌 신규 격리 스테이징용 DB 인증 및 내부 비밀값만 생성하며 소스 밖 저장한다. 기존 데이터 있는 환경에는 초기화 금지. `SKY_STAGE_DIR`는 사용자가 제공한 실제 전용 경로이다. 실환경 없는 현재 작업에서는 init하지 않았다.

```bash
infrastructure/staging/stage.sh config --quiet
infrastructure/staging/stage.sh up -d --build --wait --wait-timeout 240
infrastructure/staging/verify_db.sh
infrastructure/staging/stage.sh exec -T api python -m scripts.verify_task17_pg --disposable
infrastructure/staging/stage.sh exec -T api python -m scripts.verify_task21_pg --disposable
infrastructure/staging/stage.sh exec -T -e ENABLE_AUTH_TEST=true -e AUTH_TEST_EMAIL_ALLOWLIST=task18-refresh@example.invalid api python -m scripts.verify_task18_pg_refresh --disposable
infrastructure/staging/stage.sh exec -T api python -m scripts.task11_agent probe-state
```

신규 `verify_task21_pg`는 PG의 실제 서비스 로직을 호출하여 합성 계정 MFA 복구·인계 및 export·purge를 시험하고 모든 fixture write를 rollback하는 검사이다. 실행 전 실제 인증용 내부 비밀값(스테이징 설정), 빈 격리 DB, `0006_privacy_runtime` 필수. HTTP login, 실제 동시 요청 전체, FCM, APK 회수 및 다중 RAG 문서의 실DB 검증까지 포함하지 않는다. 기존 `verify_task17_pg`는 lock primitive, `verify_task18_pg_refresh`는 별도 트랜잭션 경쟁 검사. 둘 다 실DB 미실행. 디버그 APK 회수의 운영자 권한은 `sky_api`에 UPDATE 권한을 추가하지 말고 별도 승인 운영 환경에서 확인한다. PG 신규 테스트 및 CI는 현재 미실행/미검증이다.

모델은 실제 Ollama profile을 시작한 후 `ollama pull qwen2.5:7b` / `ollama pull bge-m3`; 실제 digest 확인 후 `features.env`의 두 digest를 직접 기록. `--profile ai --profile workers --profile live`의 서비스들을 실행한 뒤 각 worker와 scheduler의 실제 큐 처리 및 `scripts.task11_agent probe-model`, `scripts.task10_rag probe-model` 확인. 실제 외부 API/SMTP/FCM은 운영자 승인 키와 테스트 기기·동의 없으면 호출 금지. `validate_only`만 유지. 콘텐츠 승인 및 운영 공개 금지. 실제 서비스 상태/Redis 장애/PG rollback/백업 복원을 별도로 검증한다.

## 4. 실제 실행이 가능한 GitHub Actions 환경 (선택)

사용자 소유 **비공개** 저장소에 소스만 올리고 Actions에서 `TASK-21 isolated toolchain verification (manual only)`을 수동 실행. clean Python 설치/pytest/pip-audit 및 Debug 빌드·lint·unit test/실제 APK 검사 작업이 독립 실행된다. 기존 `TASK-16 private staging smoke (disposable CI only)`도 수동 실행하면 격리 스테이징과 신규 PG probe를 실행하도록 연결했다. 이번 작업에서 GitHub 저장소 업로드, Actions 실행, 서버 개통은 하지 않았다. 실행 로그를 확인하기 전 성공으로 표시 금지. 결과 APK는 개발용만이며 서명·승인된 Release가 아니다. 비공개 저장소만 사용하고 CI artifact에 실제 비밀 파일·학생 데이터 금지.

## 5. 실제 검증 기록

`logs/`에는 이번 세션의 로컬 실행 기록이 있다. 첫 SQLite UUID affinity 실패를 숨기지 않고 보존했다. Python 3.13.5 기존 환경 회귀 241 passed, 1 skipped; Python 3.12 clean 설치 미실행; 별도 3.13.5 diagnostic venv에서 pip 설치 실패. JVM 67개는 순수 JVM 검사, Kotlin syntax 21개 파일; 전체 Android compile 아님. 실제 Nginx loopback TLS 12개, 120개 로컬 기본 HTTP 요청, GPG 합성 파일 복원. 이 결과로 최종 운영 GO 판정 금지.
